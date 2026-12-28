#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
from subprocess import check_output, run

HERE = Path(__file__).resolve().parent
MESA = "959338a325b2ef29977b68cd67fd34df39a97093"
ZINK_INPUT = "4014e3dbdab0a7fb43ebc19caa589039eebe56ec5e993b3dfb1ce77842b18a36"


def require(value, message):
    if not value:
        raise SystemExit(message)


def check(path, sha):
    require(path.is_file() and not path.is_symlink(), "Expected regular file " + str(path))
    require(hashlib.sha256(path.read_bytes()).hexdigest() == sha, "SHA-256 mismatch " + str(path))


def audit_list(root, name, is_nvk=False):
    items = (HERE / name).read_text().splitlines()
    if is_nvk:
        require(items.pop(0) == (root / "nvk/MESA_BASE").read_text().strip() == MESA,
                "Wrong Mesa revision")
    paths = []
    for line in items:
        sha, path = line.split("  ", 1)
        check(root / path, sha)
        paths.append(root / path)
    return paths


def read(path):
    return json.loads(path.read_bytes())


def main():
    p = argparse.ArgumentParser(description="Read-only RC25 staging audit on a Mac. No GPU resource is opened.")
    p.add_argument("pkgroot", type=Path, help="staged root containing Library/GPUBundles")
    p.add_argument("--source", type=Path, default=HERE.parents[1], help="RC25 source tree")
    args = p.parse_args()
    src = args.source
    root = args.pkgroot / "Library/GPUBundles"
    n = root / "nvmtl"
    z = n / "zink"
    v = n / "video"
    paths = audit_list(root, "libraries.sha256")
    for variant in ("main", "zink"):
        audit_list(src, "nvk-" + variant + ".inputs", is_nvk=True)
    main_lib = n / "libvulkan_nouveau.dylib"
    symbols = check_output(["nm", "-gj", main_lib]).splitlines()
    require(b"\n".join(sorted(symbols)) + b"\n" == (n / (main_lib.name + ".syms")).read_bytes(),
            "Wrong main NVK symbol table")
    native = read(z / "NATIVE-BUILD.json")
    require(native["renderer_original_sha256"] == ZINK_INPUT, "Unexpected private renderer input")
    for name, sha in native["files"].items():
        check(z / name, sha)
    check(src / native["frontend_source"], native["frontend_source_sha256"])
    for name, sha in native["frontend_headers"].items():
        check(src / name, sha)
    for entry in read(z / "ZINK-BUILD.json")["components"].values():
        for name, sha in entry["files"].items():
            check((root if name.startswith("NVKZinkGLDriver.bundle/") else z) / name, sha)
        for name, sha in entry["source_files"].items():
            check(src / name, sha)
    gld = root / "NVKZinkGLDriver.bundle"
    props = plistlib.loads((gld / "Contents/Info.plist").read_bytes())
    require(props["NVKZinkBuildOS"] == (z / "cgl-os-build.txt").read_text().strip() == "24H326",
            "Wrong CGL / GLD build pairing")
    pin = read(src / "video/nvenc-source.json")
    video = read(v / "NVENC-BUILD.json")
    for key in ("source", "dependencies"):
        require(pin[key] == video[key], "Video source pin mismatch " + key)
    check(src / "video" / pin["overlay"], video["overlay_sha256"])
    mac = root / "NVMTLDriver.bundle/Contents/MacOS"
    for name, sha in video["files"].items():
        check((mac if name == "libnvencvt.dylib" else v) / name, sha)
    paths.append(mac / "libnvencvt.dylib")
    machos = 0
    for path in paths:
        with path.open("rb") as f:
            if f.read(4) != b"\xcf\xfa\xed\xfe":
                continue
        require(check_output(["lipo", "-archs", path]).strip() == b"x86_64", "Architecture mismatch " + path.name)
        run(["codesign", "--verify", "--strict", path], check=True)
        machos += 1
    run(["codesign", "--verify", "--strict", "--deep", gld], check=True)
    print(f"RC25 libraries OK · {len(paths)} files · {machos} x86_64 signatures · CGL 24H326")


if __name__ == "__main__":
    main()
