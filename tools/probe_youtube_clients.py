"""Which YouTube player clients pass the "confirm you're not a bot" check from this network?

Diagnostic for CI runners (cloud IPs are often bot-checked, like VPN users). Prints one line
per (video, client set). Never fails the job: the output is what matters.
    python tools/probe_youtube_clients.py
"""
from __future__ import annotations

import sys

import yt_dlp

sys.path.insert(0, ".")
from easyremix.tools import deno_path  # noqa: E402

IDS = ["jNQXAC9IVRw", "IWGnnE0S0I0", "dQw4w9WgXcQ", "9bZkp7q19f0", "BaW_jenozKc", "aqz-KE-bpKQ"]
VIDEOS = [f"https://www.youtube.com/watch?v={i}" for i in IDS]
# (label, youtube extractor args)
CLIENT_SETS = [
    ("default", {}),
    ("tv_samsung", {"player_client": ["tv_samsung"]}),
    ("visionos", {"player_client": ["visionos"]}),
    ("web_embedded", {"player_client": ["web_embedded"]}),
    ("web_safari", {"player_client": ["web_safari"]}),
    ("mweb", {"player_client": ["mweb"]}),
    ("android_vr", {"player_client": ["android_vr"]}),
    ("tv_downgraded", {"player_client": ["tv_downgraded"]}),
    ("skip webpage", {"player_skip": ["webpage", "configs"]}),
]


def probe(url, args):
    opts = {"quiet": True, "no_warnings": True, "skip_download": True}
    deno = deno_path()
    if deno:
        opts["js_runtimes"] = {"deno": {"path": deno}}
    if args:
        opts["extractor_args"] = {"youtube": args}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        fmts = info.get("formats") or []
        best = max((f.get("height") or 0 for f in fmts), default=0)
        audio = sum(1 for f in fmts if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none"))
        return f"OK   {len(fmts):3d} formats, best {best}p, {audio} audio-only"
    except Exception as exc:
        return "FAIL " + str(exc).replace("\n", " ")[:160]


def main():
    print("yt-dlp", yt_dlp.version.__version__, "deno", deno_path())
    for url in VIDEOS:
        for label, args in CLIENT_SETS:
            print(f"{url[-11:]} {label:15s} {probe(url, args)}", flush=True)
    import time

    time.sleep(30)
    print("after a 30 s pause:", flush=True)
    for url in VIDEOS[:2]:
        print(f"{url[-11:]} {'default':15s} {probe(url, {})}", flush=True)
    for url in ("https://www.youtube.com/embed/jNQXAC9IVRw", "https://music.youtube.com/watch?v=jNQXAC9IVRw",
                "https://www.youtube.com/shorts/jNQXAC9IVRw"):
        print(f"{url:50s} {probe(url, {})}", flush=True)


if __name__ == "__main__":
    main()
