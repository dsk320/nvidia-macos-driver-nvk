#!/bin/bash
set -euo pipefail
unset CDPATH
[[ $# == 2 && $EUID != 0 && $(uname -m) == x86_64 && $(uname -s) == Darwin ]] || { echo 'Use bash rc25/build-metal.sh VULKAN_INCLUDE NEW_OUTPUT on Intel macOS as a regular user.' >&2; exit 2; }
src=$(cd "$(dirname "$0")"/.. && pwd -P)
headers=$(cd "$1" && pwd -P)
test -r "$headers/vulkan/vulkan_core.h"
test "$(xcrun --sdk macosx --show-sdk-version)" = 26.2
test "$(rustc --version | cut -d' ' -f2)" = 1.98.1
mkdir "$2"
out=$(cd "$2" && pwd -P)
umask 022
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
unset MACOSX_DEPLOYMENT_TARGET
export CARGO_HOME="${CARGO_HOME:-$HOME/.cargo}" CARGO_TARGET_DIR="$out/target"
export TMPDIR="$out/tmp/" CLANG_MODULE_CACHE_PATH="$out/modules"
export RUSTFLAGS="--remap-path-prefix=$HOME=/build --remap-path-prefix=$src/translator=/src --remap-path-prefix=$CARGO_HOME=/cargo"
mkdir "$TMPDIR" "$out/bin"
cd "$src/translator/wrapper"
cargo build --offline --release --locked --target x86_64-apple-darwin -j "${JOBS:-4}"
lib=libnvmtl_translate.dylib
cp "$out/target/x86_64-apple-darwin/release/$lib" "$out/bin/$lib"
strip -S "$out/bin/$lib"
install_name_tool -id "@rpath/$lib" "$out/bin/$lib"
cd "$src/plugin"
xcrun clang -arch x86_64 -mmacosx-version-min=15.0 -bundle -Xlinker -unexported_symbols_list -Xlinker "$src/rc25/internal-ivars.txt" -fobjc-arc -O2 -DNVMTL_RELEASE=1 -Wno-protocol -Wno-incomplete-implementation -Werror=unguarded-availability-new -I"$headers" -o "$out/bin/NVMTLDriver" NVMTLDevice.m nvmtl_dlss.c dlss/elfhost.c dlss/lnxlibc.c -framework Foundation -framework Metal -framework IOSurface -framework IOKit -framework CoreFoundation -framework MetalFX -liconv
cd "$out/bin"
for f in NVMTLDriver "$lib";do
    chmod 755 "$f"
    codesign --force --sign - --timestamp=none "$f"
    codesign --verify --strict "$f"
    test "$(lipo -archs "$f")" = x86_64
    if LC_ALL=C grep -aFq "$HOME/" "$f";then echo "Build path in $f" >&2; exit 1;fi
    shasum -a 256 "$f"
done
