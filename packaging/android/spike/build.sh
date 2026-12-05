#!/usr/bin/env bash
# Candidate: run on Ubuntu 24.04 with Python 3.12, JDK 21, Android/AOSP build dependencies.
set -euo pipefail
src="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
out="$(realpath -m "${1:-$PWD/android-spike-artifacts}")"
mkdir -p "$out"
target_python=3.14.2
if [[ -v GITDONE_TARGET_PYTHON ]]; then
    target_python="$GITDONE_TARGET_PYTHON"
fi
integrated="${GITDONE_INTEGRATED_APP:-0}"
slim="${GITDONE_SLIM_QT:-0}"
stable_qa="${GITDONE_STABLE_QA:-0}"
if [[ "$stable_qa" != 0 && "$stable_qa" != 1 ]]; then echo "Invalid stable QA flag" >&2; exit 1; fi
if [[ "$slim" != 0 && "$slim" != 1 ]]; then echo "Invalid slim candidate flag" >&2; exit 1; fi
if [[ "$slim" == 1 && "$integrated" != 1 ]]; then echo "Slim requires integrated QA" >&2; exit 1; fi
if [[ "$stable_qa" == 1 && "$slim" != 1 ]]; then echo "Stable QA requires Slim" >&2; exit 1; fi
if [[ "$integrated" == 1 ]]; then target_python=3.14.10; fi
case "$target_python" in
    3.14.2) apk_name=GitDone-Android-Spike-arm64-v8a-debug.apk ;;
    3.14.10)
        apk_name=GitDone-Android-Python31410-arm64-v8a-debug.apk
        export VERSION_python3=3.14.10 VERSION_hostpython3=3.14.10
        export URL_python3='https://www.python.org/ftp/python/3.14.10/Python-3.14.10.tgz#sha256=9e4996c19ae5a3df31f10c37723661f71d3455d73bd005f79df7098e5cc13192'
        export URL_hostpython3="$URL_python3"
        ;;
    *) echo "Unsupported qualification target: $target_python" >&2; exit 1 ;;
esac
if [[ "$integrated" == 1 ]]; then apk_name=GitDone-Integrated-QA-arm64-v8a-debug.apk; fi
if [[ "$slim" == 1 ]]; then apk_name=GitDone-Slim-QA-arm64-v8a-debug.apk; fi
if [[ "$stable_qa" == 1 ]]; then apk_name=GitDone-QA-arm64-v8a-debug.apk; fi
repo="$(realpath "$src/../../..")"
app_tools="$repo/packaging/android/app"
work="$(mktemp -d)"
export XDG_CACHE_HOME="$work/cache"
export GRADLE_USER_HOME="$work/gradle"
mkdir -p "$XDG_CACHE_HOME" "$GRADLE_USER_HOME"
cleanup() {
    status=$?
    # Gradle helpers can still finish writing after assembly. Cleanup must retain the build result.
    cd /tmp
    for attempt in 1 2 3; do
        if rm -rf -- "$work"; then exit "$status"; fi
        sleep 1
    done
    echo "Temporary build cleanup incomplete; runner disposal will remove the remainder" >&2
    exit "$status"
}
trap cleanup EXIT
printf 'org.gradle.daemon=false\n' > "$GRADLE_USER_HOME/gradle.properties"
# Buildozer prints the whole process environment on failure; never put it into an uploaded artifact.
exec > >(awk '/^E ENVIRONMENT:/ {hidden=1; print "[Buildozer environment dump omitted]"; fflush(); next}
hidden && /^E Buildozer failed/ {hidden=0}
hidden {next}
{print; fflush()}' | tee "$out/BUILD.log") 2>&1
python -m venv "$work/venv"
source "$work/venv/bin/activate"
python -m pip install --no-cache-dir -r "$src/requirements-build.txt"
python -m pip freeze > "$out/pip-freeze.txt"
python --version
java -version
{
  python --version
  java -version
  printf 'PySide6=6.12.1\nShiboken6=6.12.1\nTarget CPython=%s (experimental only)\nABI=arm64-v8a\n' "$target_python"
} > "$out/toolchain-versions.txt" 2>&1
git clone --depth=1 --branch v6.12.1 https://code.qt.io/pyside/pyside-setup.git "$work/qt"
test "$(git -C "$work/qt" rev-parse HEAD)" = 64a6b68ee0c82fe10e73235113f6362593c33a9a
mkdir -p "$work/wheels" "$work/app"
if [[ "$integrated" == 1 ]]; then
    python "$app_tools/stage.py" --repo "$repo" --dest "$work/app" --manifest "$out/apk-payload-manifest.json"
    export RUSTUP_HOME="$work/rustup" CARGO_HOME="$work/cargo" RUSTUP_TOOLCHAIN=1.100.1
    rustup toolchain install 1.100.1 --profile default --target aarch64-linux-android
    rust_bin="$(dirname "$(rustup which --toolchain 1.100.1 cargo)")"
    export PATH="$rust_bin:$PATH"
    python -m pip install --no-cache-dir maturin==1.16.0
    export GITDONE_MATURIN="$work/venv/bin/maturin"
    export GITDONE_COREDEPS_REPORT="$out/apk-coredeps-manifest.json"
    rustc --version >> "$out/toolchain-versions.txt"
    "$GITDONE_MATURIN" --version >> "$out/toolchain-versions.txt"
else
    cp "$src/main.py" "$work/app/main.py"
fi
cp "$src/../../../assets/icon/gitdone-512.png" "$work/gitdone-icon.png"
(cd "$work" && sha256sum gitdone-icon.png) >> "$out/toolchain-versions.txt"
cd "$work/wheels"
base=https://download.qt.io/official_releases/QtForPython
pyside=pyside6-6.12.1-6.12.1-cp310-abi3-android_aarch64.whl
shiboken=shiboken6-6.12.1-6.12.1-cp310-abi3-android_aarch64.whl
curl -fLsS --retry 3 -o "$pyside" "$base/pyside6/$pyside"
curl -fLsS --retry 3 -o "$shiboken" "$base/shiboken6/$shiboken"
printf '%s  %s\n' c6bc0410f327d26508e5ed906ae73b5d0bd665824237a79e7e83eff9da20dae5 "$pyside" 4ebb902c62b73b24785f250b307130061b33af685c461a9c087f170af1c29fce "$shiboken" > "$out/wheel-sha256.txt"
sha256sum -c "$out/wheel-sha256.txt"
# Explicit SDK build-tools pin. The Qt downloader would otherwise install the newest available.
sdk="$HOME/.pyside6_android_deploy/android-sdk"
mkdir -p "$sdk"
cmdtools=commandlinetools-linux-14742923_latest.zip
curl -fLsS --retry 3 -o "$work/$cmdtools" "https://dl.google.com/android/repository/$cmdtools"
printf '%s  %s\n' 04453066b540409d975c676d781da1477479dde3761310f1a7eb92a1dfb15af7 "$work/$cmdtools" | sha256sum -c
unzip -q "$work/$cmdtools" -d "$sdk"
sdkmanager="$sdk/cmdline-tools/bin/sdkmanager"
"$sdkmanager" --sdk_root="$sdk" --licenses < <(yes)
"$sdkmanager" --sdk_root="$sdk" 'platform-tools' 'platforms;android-35' 'build-tools;37.0.0' < <(yes)
# Official Qt v6.12.1 downloader verifies NDK and target CPython archive hashes.
python "$work/qt/tools/cross_compile_android/main.py" --plat-name=aarch64 --sdk-path "$sdk" --download-only --skip-update --auto-accept-license
ndk="$HOME/.pyside6_android_deploy/android-ndk/android-ndk-r28c"
cat "$ndk/source.properties"
cat "$sdk/build-tools/37.0.0/source.properties"
grep -q "^Pkg.Revision=37.0.3$" "$sdk/platform-tools/source.properties"
grep -q "^Pkg.Revision=2$" "$sdk/platforms/android-35/source.properties"
cd "$work/app"
args=(--wheel-pyside "$work/wheels/$pyside" --wheel-shiboken "$work/wheels/$shiboken" --sdk-path "$sdk" --ndk-path "$ndk" --name gitdonespike --force --no-install --keep-deployment-files --verbose)
pyside6-android-deploy --init "${args[@]}"
test -s pysidedeploy.spec
test -s buildozer.spec
grep -Eq '^p4a.commit[[:space:]]*=[[:space:]]*58d21141f17c889bf8585f5665921d72028f8831[[:space:]]*$' buildozer.spec
# Qt6Core metadata normally adds INTERNET and WRITE_EXTERNAL_STORAGE; the offline spike needs neither.
python - "$work/gitdone-icon.png" "$src/../icons" "$work/icon-resources" <<'PY_PERMISSIONS'
from pathlib import Path
import re
import sys
import shutil
resources = Path(sys.argv[3])
resources.mkdir()
for source in Path(sys.argv[2]).glob("mipmap-*"):
    destination = resources / source.name
    shutil.copytree(source, destination)
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        path = destination / name
        if path.exists():
            path.rename(destination / name.replace("ic_launcher", "icon"))
p = Path("buildozer.spec")
text = p.read_text()
text, count = re.subn(r"(?m)^android\.permissions[ \t]*=.*\n", "", text)
if count != 1:
    raise SystemExit("Unexpected generated permission configuration")
text, count = re.subn(r"(?m)^icon\.filename[ \t]*=.*\n", lambda _: f"icon.filename = {sys.argv[1]}\nandroid.add_resources = {resources.as_posix()}\n", text)
if count != 1:
    raise SystemExit("Unexpected generated icon configuration")
text = text.replace("android.allow_backup = True", "android.allow_backup = False")
text = text.replace("android.api = 35", "android.api = 35\nandroid.skip_update = True")
text = text.replace("source.dir = .", "source.dir = .\nsource.exclude_dirs = deployment")
p.write_text(text)
PY_PERMISSIONS
if [[ "$target_python" == 3.14.10 ]]; then
    printf '%s  %s\n' bfa7cc4fcb26160cacf51f65ba111608d08935f59419251ad6f2ae0e6cbdc580 "$src/p4a-31410-candidate.patch" | sha256sum -c
    git clone --depth=1 --branch v2026.05.09 https://github.com/kivy/python-for-android.git "$work/p4a"
    test "$(git -C "$work/p4a" rev-parse HEAD)" = 58d21141f17c889bf8585f5665921d72028f8831
    git -C "$work/p4a" apply --check "$src/p4a-31410-candidate.patch"
    git -C "$work/p4a" apply "$src/p4a-31410-candidate.patch"
    git -C "$work/p4a" diff --check
    sed -i "/^p4a.branch = /i p4a.source_dir = $work/p4a" buildozer.spec
    printf 'p4a=%s\noverlay_sha256=%s\n' 58d21141f17c889bf8585f5665921d72028f8831 bfa7cc4fcb26160cacf51f65ba111608d08935f59419251ad6f2ae0e6cbdc580 >> "$out/toolchain-versions.txt"
fi
if [[ "$integrated" == 1 ]]; then
    git -C "$work/p4a" apply --check "$app_tools/p4a-qt-service.patch"
    git -C "$work/p4a" apply "$app_tools/p4a-qt-service.patch"
    sha256sum "$app_tools/p4a-qt-service.patch" >> "$out/toolchain-versions.txt"
    "$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android28-clang" \
        -shared -fPIC -fvisibility=hidden -O2 -Wall -Wextra \
        -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384 \
        "$work/native/bridge.c" -o "$work/libgitdonebridge.so"
    sha256sum "$work/libgitdonebridge.so" >> "$out/toolchain-versions.txt"
    python "$app_tools/cxx_runtime.py" --work "$work/cxx-runtime" --payload "$work/app" --report "$out/apk-cxx-runtime.json"
    python "$app_tools/configure.py" --cxx-runtime "$work/cxx-runtime/libc++_shared.so" --repo "$repo" --java "$work/native/java" --bridge "$work/libgitdonebridge.so"
    if [[ "$slim" == 1 ]]; then
        python "$app_tools/slim_qt.py" --recipes "$(python -c 'import configparser; c=configparser.RawConfigParser(); c.read("buildozer.spec"); print(c["app"]["p4a.local_recipes"])')" \
            --pyside "$work/wheels/$pyside" --shiboken "$work/wheels/$shiboken" \
            --app "$work/app" --spec buildozer.spec --report "$out/apk-slim-qt-plan.json"
    fi
fi
if [[ "$stable_qa" == 1 ]]; then
    python "$repo/packaging/android/qa/configure.py" --spec buildozer.spec --version-code "${GITDONE_QA_VERSION_CODE:?Stable QA requires a version code}"
fi
python -m buildozer android debug
cp pysidedeploy.spec "$out/pysidedeploy.spec"
test ! -f buildozer.spec || cp buildozer.spec "$out/buildozer.spec"
# Upstream deploy can catch an exception and exit 0, so artifact presence is mandatory.
mapfile -t apks < <(find . -maxdepth 2 -type f -name '*.apk')
test "${#apks[@]}" = 1
apk="$out/$apk_name"
cp "${apks[0]}" "$apk"
tools="$sdk/build-tools/37.0.0"
"$tools/aapt" dump badging "$apk" > "$out/apk-badging.txt"
"$tools/aapt" dump permissions "$apk" > "$out/apk-permissions.txt"
"$tools/aapt" dump xmltree "$apk" AndroidManifest.xml > "$out/apk-manifest.xmltree.txt"
if [[ "$stable_qa" == 1 ]]; then
    grep -q "package: name='io.github.batlh.gitdoneqa'" "$out/apk-badging.txt"
elif [[ "$slim" == 1 ]]; then
    grep -q "package: name='io.github.batlh.gitdoneslimqa'" "$out/apk-badging.txt"
elif [[ "$integrated" == 1 ]]; then
    grep -q "package: name='io.github.batlh.gitdoneintegrationqa'" "$out/apk-badging.txt"
else
    grep -q "package: name='org.gitdonespike.gitdonespike'" "$out/apk-badging.txt"
fi
grep -q "^sdkVersion:'28'" "$out/apk-badging.txt"
grep -q "^targetSdkVersion:'35'" "$out/apk-badging.txt"
grep -q '^application-debuggable' "$out/apk-badging.txt"
grep -Eq 'android:allowBackup.*0x0$' "$out/apk-manifest.xmltree.txt"
"$tools/apksigner" verify --verbose "$apk" > "$out/apk-signature.txt"
"$tools/zipalign" -c -P 16 -v 4 "$apk" > "$out/apk-zipalign.txt"
grep -Eq "^native-code: 'arm64-v8a'[[:space:]]*$" "$out/apk-badging.txt"
python "$src/verify_native.py" "$apk" > "$out/apk-elf-alignment.txt"
python - "$apk" <<'PY_ICON' > "$out/apk-icon-resources.txt"
import sys
import zipfile
with zipfile.ZipFile(sys.argv[1]) as archive:
    for qualifier in ("v26", "v33"):
        names = [name for name in archive.namelist() if "mipmap-anydpi-" + qualifier in name and name.endswith("/icon.xml")]
        assert len(names) == 1, (qualifier, names)
        print(names[0], "adaptive icon resource present")
PY_ICON
python - "$apk" "$target_python" <<'PY_VERSION' > "$out/apk-cpython-version.txt"
import re
import sys
import zipfile
with zipfile.ZipFile(sys.argv[1]) as archive:
    name = "lib/arm64-v8a/libpython3.14.so"
    data = archive.read(name)
    version = sys.argv[2].encode("ascii")
    assert re.search(rb"(?<![0-9.])" + re.escape(version) + rb"(?![0-9.])", data), "CPython marker absent"
    print(name, sys.argv[2], "static version marker detected; device runtime UNVERIFIED")
PY_VERSION
if grep -qi 'uses-permission' "$out/apk-permissions.txt"; then
    echo 'FAIL: permission-free spike has an unexpected Android permission' >&2
    exit 1
fi
grep -q 'Verified using v2 scheme (APK Signature Scheme v2): true' "$out/apk-signature.txt"
if [[ "$integrated" == 1 ]]; then
    slim_verify=()
    if [[ "$slim" == 1 ]]; then slim_verify=(--slim-plan "$out/apk-slim-qt-plan.json"); fi
    python "$app_tools/verify.py" "${slim_verify[@]}" --apk "$apk" --out "$out" --app "$work/app" \
        --bridge "$work/libgitdonebridge.so" --dexdump "$tools/dexdump" \
        --readelf "$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
else
python - "$apk" "$src/main.py" <<'PY_PAYLOAD' > "$out/apk-private-content.txt"
import zipfile, tarfile, hashlib, sys
from pathlib import Path
with zipfile.ZipFile(sys.argv[1]) as z, z.open('assets/private.tar') as f, tarfile.open(fileobj=f, mode='r|*') as t:
    seen = {}
    for m in t:
        if m.isfile():
            seen[m.name] = hashlib.sha256(t.extractfile(m).read()).hexdigest()
    assert set(seen) == {'main.py', 'p4a_env_vars.txt', 'sitecustomize.py'}, seen
    assert seen['main.py'] == hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest()
    for name, sha in sorted(seen.items()):
        print(name, sha)
    print('Exact expected private payload: PASS')
PY_PAYLOAD
fi
(cd "$out" && sha256sum "$apk_name" > SHA256SUMS.txt)
