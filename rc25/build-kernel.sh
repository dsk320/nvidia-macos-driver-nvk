#!/bin/bash
set -euo pipefail
umask 077
unset CDPATH PYTHONOPTIMIZE PYTHONPATH GIT_DIR GIT_WORK_TREE KMS_ARCHIVE NM_TAHOE FB_DEFS RE MACOSX_DEPLOYMENT_TARGET MINVER
fail() { printf 'STOP: %s\n' "$*" >&2; exit 2; }
[[ $# == 2 ]] || fail 'Usage: bash rc25/build-kernel.sh PRISTINE_OGKM NEW_BUILD_DIR'
[[ $EUID != 0 && $(uname -s) == Darwin && $(uname -m) == x86_64 && $(sysctl -n hw.optional.arm64 2>/dev/null || echo 0) != 1 ]] || fail 'Run as a regular user on Intel macOS.'
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Library/Developer/CommandLineTools}"
export PATH="$DEVELOPER_DIR/usr/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PYTHONDONTWRITEBYTECODE=1
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
[[ $(xcrun --sdk macosx --show-sdk-version) == 15.5 ]] || fail 'Select the macOS 15.5 SDK for this build.'
export NV_VERSION=620.70.06 JOBS="${JOBS:-3}"
[[ $JOBS =~ ^[1-9][0-9]?$ ]] || fail 'Set JOBS to an integer from 1 to 99.'
src=$(cd "$(dirname "$0")/.." && pwd -P)
input=$(cd "$1" && pwd -P)
[[ $(git -C "$input" rev-parse HEAD) == e6a2e01579fbbd1ca2ed43fef2ee2589e9bd8bd9 ]] || fail 'Use the NVIDIA 620.70.06 checkout.'
status=$(git -C "$input" status --porcelain --untracked-files=all)
[[ -z "$status" ]] || fail 'The NVIDIA checkout is not clean.'
mkdir "$2"
work=$(cd "$2" && pwd -P)
export TMPDIR="$work/tmp/" CLANG_MODULE_CACHE_PATH="$work/modules"
mkdir "$TMPDIR" "$work/core" "$work/kexts"
export OGKM="$work/core/ogkm-$NV_VERSION"
xcrun clang --version
mkdir -p "$work/recipes/build"
ln -s "$src/kexts" "$work/recipes/kexts"
cp "$src/build/"{warn_ceiling.sh,warnings.txt} "$work/recipes/build/"
cat > "$work/recipes/build/check-identity.py" <<'PY'
from pathlib import Path
import os, pwd, re, socket, sys
data = Path(sys.argv[1]).read_bytes().lower()
user = pwd.getpwuid(os.getuid()).pw_name.encode().lower()
host = socket.gethostname().split(".")[0].encode().lower()
markers = [user + b'@', b'/' + user + b'/', b'/' + host + b'/']
markers += [os.fsencode(Path.home()).lower(), os.fsencode(sys.argv[2]).lower()]
markers += [value for value in (user, host) if len(value) >= 8]
host_id = re.search(rb'[a-z0-9._-]+@' + re.escape(host) + rb'(?=[.\s\x00]|$)', data)
if host_id or b'release build (nullmoth systems)' not in data or any(m in data for m in markers):
    raise SystemExit('Unexpected archive identity or local path. Do not distribute.')
PY
export KERNEL_RECIPES="$work/recipes/build"
python3 - "$src/build" "$KERNEL_RECIPES" <<'PY'
from pathlib import Path
import sys
source, output = map(Path, sys.argv[1:])
for name, archive in [('build_rm620.sh', 'libnvkernel.a'), ('build_kms620.sh', 'libnvkms.a')]:
    original = (source/name).read_text()
    start = original.index('left=$(strings -a "$O/' + archive + '"')
    end = original.index('shasum -a 256 "$O/' + archive + '"', start)
    check = 'python3 "$KERNEL_RECIPES/check-identity.py" "$O/' + archive + '" "$B" || exit 6\n'
    (output/name).write_text(original[:start] + check + original[end:])
agdc = (source/'build_agdc.sh').read_text()
if agdc.count('-mmacosx-version-min=15.0') != 2:
    raise SystemExit('Unexpected AGDC build recipe')
(output/'build_agdc.sh').write_text(agdc.replace('-mmacosx-version-min=15.0', '-mmacosx-version-min=15.5'))
PY
bash "$KERNEL_RECIPES/build_rm620.sh" "$work/core" "$input"
bash "$KERNEL_RECIPES/build_kms620.sh" "$work/core"
bash "$src/build/build_nvrm.sh" "$src/kexts/NVRM" "$OGKM" "$work/rm"
bash "$KERNEL_RECIPES/build_agdc.sh" "$src/kexts/NVRMAGDC" "$work/agdc"
export MACOSX_DEPLOYMENT_TARGET=15.5 MINVER=15.5
export FB_DEFS="-DNVRMFB_DPMS_AUDIO_DEFAULT=1 -DNVRMFB_WAKE_MODE_REMAP=1 -DNVRMFB_VBL_REQUESTS=0"
bash "$src/build/accel_build_all.sh" "$src/kexts/NVRM" "$work/accel"
bash "$src/build/fb_build.sh" "$src/kexts" "$work/fb"
out="$work/kexts"
mkdir "$out/15" "$out/26" "$out/comparison"
cp -R "$work/rm/NVRM.kext" "$work/accel/15/NVAccel.kext" "$work/fb/NVRMFB.kext" "$out/15/"
cp -R "$work/agdc/NVRMAGDC.kext" "$out/comparison/"
cp -R "$work/accel/26/NVAccel.kext" "$out/26/"
targets=("$out/15/"*.kext "$out/26/NVAccel.kext" "$out/comparison/NVRMAGDC.kext")
python3 - "${targets[@]}" <<'PY'
from pathlib import Path
import plistlib, sys
for arg in sys.argv[1:]:
    path = Path(arg)
    name = path.stem
    info = path / 'Contents/Info.plist'
    data = plistlib.loads(info.read_bytes())
    if data.get('CFBundleExecutable') != name or data.get('CFBundleIdentifier') != 'com.nullmoth.'+name:
        raise SystemExit('Unexpected bundle metadata for '+name)
    data.update(CFBundleVersion='3.4.1', CFBundleShortVersionString='3.4.1')
    if name == 'NVAccel':
        data['IOKitPersonalities']['NVAccel']['IOGLBundleName']='NVKZinkGLDriver'
    info.write_bytes(plistlib.dumps(data,sort_keys=False))
PY
for bundle in "${targets[@]}"; do
    name=$(basename "$bundle" .kext)
    image="$bundle/Contents/MacOS/$name"
    [[ $(lipo -archs "$image") == x86_64 ]] || fail "Expected x86_64 in $name"
    codesign --force --sign - --timestamp=none "$bundle"
    codesign --verify --strict --deep "$bundle"
    dwarfdump --uuid "$image"
done
bash "$src/build/check_kext_libraries.sh" "${targets[@]}"
(cd "$out" && find . -type f | LC_ALL=C sort | while IFS= read -r file; do shasum -a 256 "$file"; done) > "$work/kernel.sha256"
echo 'Build complete. Keep stock NVRMAGDC for RC25. The 26 variant has not been boot tested.'
