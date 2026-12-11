#!/bin/sh
# Builds the Android APK with buildozer (Linux or WSL; needs Java 17 and the usual
# buildozer packages - see the android-apk job in .github/workflows/build.yml).
# The result is android/bin/easyremix-<version>-arm64-v8a-debug.apk
set -e
cd "$(dirname "$0")"
rm -rf easyremix
cp -r ../easyremix ./easyremix
cp ../assets/icon.png ./icon.png
python3 share_aar/build_aar.py   # FileProvider for sharing videos (merged into the manifest)
# p4a recreates this helper virtualenv on every build; a copy restored from the CI cache
# would mix old and new pip files, so start it fresh.
rm -rf .buildozer/android/platform/build-*/build/venv
# buildozer installs the newest Android build-tools it sees listed, including release candidates
# that Google does not actually serve (e.g. 38.0.0rc1: "Failed to find package", then "Aidl not
# found"). Make it pick the newest stable version.
python3 - <<'PY'
import buildozer.targets.android as m
path = m.__file__
src = open(path).read()
old = "            build_tools_versions.append(parse(version))"
new = ("            if not parse(version).is_prerelease:  # patched by EasyRemix build.sh\n"
       "                build_tools_versions.append(parse(version))")
if new not in src and old in src:
    open(path, "w").write(src.replace(old, new))
    print("buildozer: skipping pre-release build-tools")
PY
# version code = "10" + minapi + MMmmpp, with "0.7" meaning 0.70 (see buildozer.spec)
APP_ANDROID_NUMERIC_VERSION=$(python3 ../tools/android_version_code.py ../easyremix/__init__.py)
export APP_ANDROID_NUMERIC_VERSION
echo "Android version code: $APP_ANDROID_NUMERIC_VERSION"
yes | buildozer -v android debug
