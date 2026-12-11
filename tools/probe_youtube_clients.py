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

VIDEOS = ["https://www.youtube.com/watch?v=jNQXAC9IVRw", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"]
CLIENT_SETS = [None, ["tv_samsung"], ["visionos"], ["tv_simply"], ["tv"], ["web_embedded"], ["mweb"],
               ["web_safari"], ["android_vr"], ["ios"], ["web"], ["tv_downgraded"]]


def probe(url, clients):
    opts = {"quiet": True, "no_warnings": True, "skip_download": True}
    deno = deno_path()
    if deno:
        opts["js_runtimes"] = {"deno": {"path": deno}}
    if clients:
        opts["extractor_args"] = {"youtube": {"player_client": clients}}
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
        for clients in CLIENT_SETS:
            print(f"{url[-11:]} {','.join(clients) if clients else 'default':15s} {probe(url, clients)}", flush=True)


if __name__ == "__main__":
    main()
