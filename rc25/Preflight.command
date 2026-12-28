#!/bin/bash
set -euo pipefail
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
cd "$(dirname "$0")"
[[ $(uname -m) == x86_64 && $(sysctl -n hw.optional.arm64 2>/dev/null || echo 0) != 1 && $(sw_vers -buildVersion) == 24H326 ]] || { echo 'RC25 requires an Intel Mac environment on macOS 15.8.4 build 24H326.' >&2; exit 1; }
[[ -f SHA256SUMS && ! -L SHA256SUMS ]]
shasum -a 256 --strict -c SHA256SUMS --quiet
/bin/bash sums_complete.sh "$PWD"
[[ $(find . -type l | wc -l | tr -d ' ') == 2 ]]
[[ $(readlink Library/GPUBundles/nvmtl/libvulkan.dylib) == libvulkan.1.dylib ]]
[[ $(readlink Library/GPUBundles/nvmtl/libvulkan.1.dylib) == libvulkan.1.4.362.dylib ]]
for v in 15 26; do
    (cd "Library/NullMoth/kexts/$v" && shasum -a 256 --strict -c SHA256SUMS --quiet)
done
for b in Library/Extensions/*.kext Library/NullMoth/kexts/*/*.kext Library/GPUBundles/*.bundle; do
    codesign --verify --strict --deep "$b"
done
cmp Library/GPUBundles/{NVMTLDriver.bundle/Contents/MacOS,nvmtl}/libnvmtl_translate.dylib
[[ -x Library/GPUBundles/nvmtl/zink/gld_bundle_probe && -x dlss/nm_unzstd ]]
/bin/bash nullmoth-runtime-check.sh "$PWD" "$(sw_vers -productVersion)" >/dev/null
ioreg -r -c IOPCIDevice -d 1 | awk '/"vendor-id" = <de100000>/{nv=1} /"device-id" = </{if(match($0, /<[0-9a-f]+>/)) d=substr($0, RSTART+1,4)} /^\+-o|^ *\}/{if(nv && d!="") {print "NVIDIA PCI ID " toupper(substr(d,3,2) substr(d,1,2)); found=1} nv=0; d=""} END{exit !found}'
echo 'RC25 文件、签名、系统版本检查通过。还需核对 GPU 和启动条件。'
echo 'RC25 package checks passed. Confirm GPU support and boot requirements before installing.'
