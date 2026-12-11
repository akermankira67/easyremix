import os
import shutil
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from easyremix import downloader, ytlogin  # noqa: E402


@pytest.fixture
def data_home(tmp_path, monkeypatch):
    monkeypatch.setattr(ytlogin, "app_dir", lambda: str(tmp_path))
    return tmp_path


COOKIES = [
    {"name": "LOGIN_INFO", "value": "AFmm:abc==", "domain": ".youtube.com", "path": "/", "secure": True,
     "expires": 1900000000.5, "session": False},
    {"name": "PREF", "value": "f6=40000000", "domain": ".youtube.com", "path": "/", "secure": True,
     "expires": -1, "session": True},
    {"name": "SID", "value": "g.a0", "domain": ".google.com", "path": "/", "secure": False, "expires": 1900000000},
    {"name": "tracker", "value": "1", "domain": ".example.com", "path": "/", "expires": 1900000000},
]


def test_cookies_txt_keeps_only_youtube_and_google():
    text = ytlogin.to_netscape(COOKIES)
    assert text.startswith("# Netscape HTTP Cookie File")
    rows = [line.split("\t") for line in text.splitlines() if line and not line.startswith("#")]
    assert [r[5] for r in rows] == ["LOGIN_INFO", "PREF", "SID"]
    login = rows[0]
    assert login == [".youtube.com", "TRUE", "/", "TRUE", "1900000000", "LOGIN_INFO", "AFmm:abc=="]
    assert rows[1][4] == "0"  # session cookie


def test_cookies_txt_is_readable_by_yt_dlp(tmp_path):
    from yt_dlp.cookies import YoutubeDLCookieJar

    path = ytlogin.save_cookies(COOKIES, str(tmp_path / "c.txt"))
    jar = YoutubeDLCookieJar(path)
    jar.load(ignore_discard=True, ignore_expires=True)
    assert {c.name for c in jar} == {"LOGIN_INFO", "PREF", "SID"}


def test_login_is_detected_only_with_youtube_login_cookie():
    assert ytlogin.has_login(COOKIES)
    assert not ytlogin.has_login([c for c in COOKIES if c["name"] != "LOGIN_INFO"])


def test_signed_in_and_sign_out(data_home):
    assert not ytlogin.signed_in()
    ytlogin.save_cookies(COOKIES)
    os.makedirs(ytlogin.profile_dir())
    assert ytlogin.signed_in() and ytlogin.saved_at()
    ytlogin.sign_out()
    assert not ytlogin.signed_in()
    assert not os.path.exists(ytlogin.profile_dir())


def test_default_browser_is_offered_first(monkeypatch, tmp_path):
    exes = {}
    for name in ("Chrome", "Opera", "Edge"):
        exes[name] = str(tmp_path / f"{name}.exe")
        open(exes[name], "w").close()
    monkeypatch.setattr(ytlogin, "_candidates", lambda: [(n, [exes[n]]) for n in ("Chrome", "Opera", "Edge")])
    monkeypatch.setattr(ytlogin, "_default_browser_name", lambda: "Opera")
    assert [n for n, _ in ytlogin.find_browsers()] == ["Opera", "Chrome", "Edge"]


def test_bot_check_error_points_to_sign_in():
    msg = downloader.friendly_error("ERROR: [youtube] abc: Sign in to confirm you're not a bot.")
    assert "Sign in" in msg and "YouTube account" in msg


def test_download_uses_saved_login(monkeypatch, tmp_path):
    seen = {}

    class FakeYDL:
        def __init__(self, opts):
            seen.update(opts)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def download(self, urls):
            raise RuntimeError("stop here")

    import yt_dlp

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL)
    cookies = tmp_path / "c.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n")
    with pytest.raises(Exception):
        downloader.download("https://youtu.be/x", str(tmp_path), cookie_file=str(cookies), resume_attempts=0,
                            sleep=lambda s: None)
    assert seen.get("cookiefile") == str(cookies)
    assert "cookiesfrombrowser" not in seen


def _chrome():
    for p in ("/usr/bin/google-chrome", "/opt/pw-browsers/chromium/chrome-linux/chrome"):
        if os.path.isfile(p):
            return p
    return shutil.which("chromium") or shutil.which("google-chrome")


@pytest.mark.skipif(not _chrome(), reason="no Chromium browser installed")
def test_real_browser_sign_in_flow(data_home):
    """Starts a real (headless) browser, 'signs in' by setting the login cookie, checks it is saved."""
    window = ytlogin.LoginWindow(_chrome(), url="about:blank")
    window.open(["--headless=new", "--no-sandbox"])

    def sign_in_later():
        for _ in range(60):
            if window.ready():
                break
            time.sleep(0.5)
        time.sleep(1)
        window._call("Storage.setCookies", {"cookies": [
            {"name": "LOGIN_INFO", "value": "AFmm:test", "domain": ".youtube.com", "path": "/", "secure": True,
             "expires": time.time() + 86400}]})

    threading.Thread(target=sign_in_later, daemon=True).start()
    path = ytlogin.wait_for_login(window, poll=0.5, timeout=60)
    assert ytlogin.signed_in()
    assert "\tLOGIN_INFO\tAFmm:test" in open(path).read()
    time.sleep(1)
    assert not window.ready()  # window closed after saving


BOT = ("ERROR: [youtube] IWGnnE0S0I0: Sign in to confirm you’re not a bot. This helps protect our community. "
       "Use --cookies-from-browser or --cookies for the authentication.")


def _fake_ydl(monkeypatch, fail_times, message=BOT):
    """yt-dlp stand-in: the first ``fail_times`` runs fail with ``message``; records every run's options."""
    import yt_dlp

    runs = []

    class FakeYDL:
        def __init__(self, opts):
            runs.append(dict(opts))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download):
            if len(runs) <= fail_times:
                raise yt_dlp.utils.DownloadError(message)
            return {"requested_downloads": [{"filepath": "video.mp4"}]}

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL)
    return runs


def _clients(run):
    return (run.get("extractor_args") or {}).get("youtube", {}).get("player_client")


def test_bot_check_tries_other_youtube_players_first(monkeypatch, tmp_path):
    runs = _fake_ydl(monkeypatch, fail_times=2)
    log = []
    path = downloader.download("https://www.youtube.com/watch?v=IWGnnE0S0I0", str(tmp_path), on_log=log.append,
                               sleep=lambda s: None)
    assert path == "video.mp4"
    assert [_clients(r) for r in runs] == [None, *downloader.YT_FALLBACK_CLIENTS[:2]]
    assert any("not a bot - trying another way" in m for m in log)


def test_bot_check_everywhere_asks_to_sign_in(monkeypatch, tmp_path):
    runs = _fake_ydl(monkeypatch, fail_times=99)
    with pytest.raises(downloader.DownloadFailed) as info:
        downloader.download("https://youtu.be/IWGnnE0S0I0", str(tmp_path), sleep=lambda s: None)
    exc = info.value
    assert len(runs) == 1 + len(downloader.YT_FALLBACK_CLIENTS)  # every way once, no pointless restarts
    assert exc.needs_login and not exc.resumable
    assert "Options -> YouTube account -> Sign in" in exc.hint
    assert "not a bot" in exc.details


def test_bot_check_with_saved_login_retries_without_it_and_says_expired(monkeypatch, tmp_path):
    runs = _fake_ydl(monkeypatch, fail_times=99)
    cookies = tmp_path / "c.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n")
    with pytest.raises(downloader.DownloadFailed) as info:
        downloader.download("https://youtu.be/IWGnnE0S0I0", str(tmp_path), cookie_file=str(cookies),
                            sleep=lambda s: None)
    assert runs[0]["cookiefile"] == str(cookies)
    assert all("cookiefile" not in r for r in runs[1:])
    assert len(runs) == 2 + len(downloader.YT_FALLBACK_CLIENTS)
    assert info.value.needs_login and "expired" in info.value.hint


def test_other_sites_do_not_get_youtube_fallbacks(monkeypatch, tmp_path):
    runs = _fake_ydl(monkeypatch, fail_times=99, message="ERROR: [TikTok] 1: Sign in to confirm you're not a bot")
    with pytest.raises(downloader.DownloadFailed):
        downloader.download("https://www.tiktok.com/@a/video/1", str(tmp_path), sleep=lambda s: None)
    assert len(runs) == 1


def test_age_check_is_not_a_bot_check():
    msg = "ERROR: [youtube] x: Sign in to confirm your age. This video may be inappropriate for some users."
    assert not downloader.is_bot_check(msg)
    assert downloader.is_bot_check(BOT)
    assert downloader.is_bot_check(BOT + " See the wiki page for usage and how to manage cookies")
    assert downloader.is_bot_check("ERROR: [youtube] x: Sign in to confirm you're human. This helps protect")
    exc = downloader.DownloadFailed.from_message(msg)
    assert not exc.needs_login and "age-restricted" in exc.hint


@pytest.mark.parametrize("url,yes", [
    ("https://www.youtube.com/watch?v=x", True), ("https://youtu.be/x", True), ("https://m.youtube.com/shorts/x", True),
    ("https://music.youtube.com/watch?v=x", True), ("https://www.tiktok.com/@a/video/1", False),
    ("https://notyoutube.com/x", False), ("https://youtube.com.evil.example/x", False),
])
def test_is_youtube(url, yes):
    assert downloader.is_youtube(url) is yes
