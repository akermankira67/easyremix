"""Android version code for EasyRemix's version, printed for android/build.sh.

python-for-android's own code is "10" + minapi + the version's numbers in 2-digit groups, so
0.69.52 -> 10246952. Read naively, "0.7" would give 10247: lower, and phones would refuse the
update. EasyRemix versions go 0.69 -> 0.7 -> 0.71, i.e. "0.7" is 0.70, so a one-digit minor
version is padded on the right: 0.7 -> 0.70.00 -> 10247000.
    python tools/android_version_code.py easyremix/__init__.py
"""
from __future__ import annotations

import re
import sys

MIN_API = 24  # android.minapi in android/buildozer.spec


def version_code(version: str, min_api: int = MIN_API) -> int:
    parts = (re.findall(r"\d+", version) + ["0", "0", "0"])[:3]
    major, minor, patch = parts
    if len(minor) == 1:
        minor += "0"
    return int(f"10{min_api}{int(major) * 10000 + int(minor) * 100 + int(patch)}")


def main(path: str) -> None:
    text = open(path, encoding="utf-8").read()
    version = re.search(r"""__version__\s*=\s*["']([^"']+)["']""", text).group(1)
    print(version_code(version))


if __name__ == "__main__":
    main(sys.argv[1])
