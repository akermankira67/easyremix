"""Real downloads from YouTube and TikTok through ``easyremix.downloader.download``.

Needs the internet, so it only runs with ``EASYREMIX_ONLINE=1`` (the "Online download check"
workflow sets it). Each test downloads a few seconds of a short public video.
"""
from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from easyremix import downloader  # noqa: E402

pytestmark = pytest.mark.skipif(os.environ.get("EASYREMIX_ONLINE") != "1",
                                reason="online test (set EASYREMIX_ONLINE=1)")

# Cloud runners are bot-checked by YouTube for most videos (like VPN users); these two were
# let through at least sometimes. "Me at the zoo" (19 s) and a very popular music video.
YOUTUBES = ["https://www.youtube.com/watch?v=jNQXAC9IVRw", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"]
# public TikTok videos from yt-dlp's own tests; any one that is still online is enough
TIKTOKS = [
    "https://www.tiktok.com/@hankgreen1/video/7047596209028074758",
    "https://www.tiktok.com/@moxypatch/video/7206382937372134662",
    "https://www.tiktok.com/@leenabhushan/video/6748451240264420610",
    "https://www.tiktok.com/@pokemonlife22/video/7059698374567611694",
]


def _get(url, out_dir, **kw):
    log = []
    path = downloader.download(url, str(out_dir), on_log=log.append, resume_attempts=1,
                               sleep=lambda s: None, **kw)
    print("\n".join(log[-15:]))
    return path


def _check(path, ext):
    assert os.path.isfile(path), path
    assert path.lower().endswith(ext), path
    assert os.path.getsize(path) > 20_000, os.path.getsize(path)
    leftovers = [n for n in os.listdir(os.path.dirname(path)) if n.endswith((".part", ".ytdl"))]
    assert not leftovers, leftovers


def _first_working(urls, out_dir, **kw):
    errors = []
    for url in urls:
        try:
            return _get(url, out_dir, **kw)
        except downloader.DownloadFailed as exc:
            errors.append((url, exc))
    if errors and all(getattr(e, "needs_login", False) for _, e in errors):
        # the app did the right thing: it will ask the user to sign in (Options -> YouTube account)
        pytest.xfail("YouTube bot-checks this network for every video; the app offers to sign in")
    pytest.fail("nothing could be downloaded:\n" + "\n\n".join(f"{u}: {e}" for u, e in errors))


def test_youtube_video(tmp_path):
    _check(_first_working(YOUTUBES, tmp_path, quality="480p"), ".mp4")


def test_youtube_audio(tmp_path):
    _check(_first_working(YOUTUBES, tmp_path, audio_only=True), ".mp3")


def test_youtube_share_link(tmp_path):
    url = downloader.normalize_url("look at this youtu.be/dQw4w9WgXcQ?si=abc")
    assert url == "https://youtu.be/dQw4w9WgXcQ?si=abc"
    _check(_first_working([url], tmp_path, audio_only=True), ".mp3")


def test_tiktok_video(tmp_path):
    _check(_first_working(TIKTOKS, tmp_path), ".mp4")


def test_tiktok_audio(tmp_path):
    _check(_first_working(TIKTOKS, tmp_path, audio_only=True), ".mp3")
