#!/bin/bash
set -euo pipefail
[[ $# == 1 && $EUID != 0 && $(uname -m) == x86_64 ]] || exit 2
umask 077
ulimit -c 0
src=$(cd "$(dirname "$0")"/probes && pwd -P)
pkg=$(cd "$1" && pwd -P)
g="$pkg/Library/GPUBundles"
f="$g/NVMTLDriver.bundle/Contents/MacOS"
codesign --verify --strict --deep "$g/NVMTLDriver.bundle"
cmp "$g/nvmtl/libnvmtl_translate.dylib" "$f/libnvmtl_translate.dylib"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
mkdir air sass tmp
export TMPDIR="$PWD/tmp/" NVMTL_AIRCACHE="$PWD/air" NVMTL_SASS_CACHE="$PWD/sass"
export NVMTL_PROCESS_ENV=1 NVMTL_LOG_PATH="$PWD/driver.log" NVMTL_NO_FAILED_AIR=1
export NVMTL_SPVCACHE_KEEP_STALE=1 MESA_SHADER_CACHE_DISABLE=true NVMTL_ICD_LIB="$g/nvmtl/libvulkan_nouveau.dylib"
export CLANG_MODULE_CACHE_PATH="$PWD/modules"
xcrun clang -arch x86_64 -mmacosx-version-min=15.0 -O2 -Wall -Wextra -fobjc-arc "$src/local.m" -o probe -framework Foundation -framework Metal -framework IOKit
for n in arg local; do
    xcrun -sdk macosx metal -std=metal3.0 -c "$src/$n.metal" -o "$n.air"
    xcrun -sdk macosx metallib "$n.air" -o "$n.metallib"
    ./probe "$f/NVMTLDriver" "$PWD/$n.metallib" | tee "$n.out"
    grep -q 'mismatched=0 maxErr=0 PASS' "$n.out"
done
hash=$(shasum -a 256 "$f/libnvmtl_translate.dylib" | cut -d' ' -f1)
grep -F 'translate: opened' "$NVMTL_LOG_PATH" | grep -F "$f/libnvmtl_translate.dylib" | grep -F "sha256-$hash" >/dev/null
echo 'PASS staged plugin, translator identity and pixel checks'
