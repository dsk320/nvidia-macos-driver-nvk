#!/bin/bash
# Build just the changed module in a local output folder. No loading or installation.
set -euo pipefail
cd "$(dirname "$0")"
: "${OGKM:?Specify the patched OGKM 620.70.06 source used for RC6}"
export OGKM="$(cd "$OGKM" && pwd)"
export DEVELOPER_DIR=/Library/Developer/CommandLineTools
export PATH="$DEVELOPER_DIR/usr/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export SDKROOT="$(xcrun --show-sdk-path)"
export MACOSX_DEPLOYMENT_TARGET=15.5 MINVER=15.5
unset NM_TAHOE RE
export FB_DEFS="-DNVRMFB_DPMS_AUDIO_DEFAULT=1 -DNVRMFB_WAKE_MODE_REMAP=1"
target="${1:-$PWD/out-w1-w2}"
bash build/fb_build.sh "$PWD/kexts" "$target"
dwarfdump --uuid "$target/NVRMFB.kext/Contents/MacOS/NVRMFB"
