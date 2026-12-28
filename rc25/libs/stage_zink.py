#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "build"))
from record_zink_runtime import COMPONENTS


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, msg):
    if not ok:
        raise SystemExit(msg)


def rpaths(path):
    load = subprocess.check_output(["otool", "-l", path], text=True)
    return re.findall(r"cmd LC_RPATH\n.*?path (.+?) \(offset", load, re.S)


def relocate(binary, rpath, bundle=None):
    for old in rpaths(binary):
        subprocess.run(["install_name_tool", "-delete_rpath", old, binary], check=True)
    subprocess.run(["install_name_tool", "-add_rpath", rpath, binary], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", bundle or binary], check=True)
    subprocess.run(["codesign", "--verify", "--strict", bundle or binary], check=True)
    require(rpaths(binary) == [rpath], "Unexpected rpath " + binary.name)


def main():
    p = argparse.ArgumentParser(description="Relocate a local Zink build into a new staging directory")
    p.add_argument("input", type=Path, help="Zink output containing both build records")
    p.add_argument("renderer", type=Path, help="the unrelocated private NVK input")
    p.add_argument("output", type=Path, help="new staging root containing Library/GPUBundles")
    p.add_argument("--reference-native", type=Path, help="retain the RC25 build record for identical outputs")
    args = p.parse_args()
    src = args.input.resolve(strict=True)
    native = json.loads((src / "NATIVE-BUILD.json").read_bytes())
    records = json.loads((src / "ZINK-BUILD.json").read_bytes())
    require(native["renderer_original_sha256"] == sha(args.renderer), "Renderer input mismatch")
    require(native["frontend_source"] == "nvk/native-macos/bridge.mm", "Wrong bridge source")
    require(native["frontend_source_sha256"] == sha(ROOT / native["frontend_source"]), "Wrong bridge hash")
    for name, value in native["frontend_headers"].items():
        require(sha(ROOT / name) == value, "Wrong frontend header " + name)
    bundle = "NVKZinkGLDriver.bundle"
    names = {"libnvk_renderer.dylib", "libnvk_zink_vulkan.dylib"}
    require(native["files"] == {k: sha(src / k) for k in names}, "Native input mismatch")
    for component, (files, sources) in COMPONENTS.items():
        rec = records["components"][component]
        require(rec["files"] == {f: sha(src / f) for f in files}, "Component mismatch " + component)
        require(rec["source_files"] == {f: sha(ROOT / f) for f in sources}, "Sources differ " + component)
        names.update(f for f in files if not f.startswith(bundle + "/"))
    require((src / "cgl-os-build.txt").read_text().strip() ==
            plistlib.loads((src / bundle / "Contents/Info.plist").read_bytes())["NVKZinkBuildOS"],
            "Inconsistent GLD and CGL identities")
    args.output.mkdir(parents=True, exist_ok=False)
    root = args.output / "Library/GPUBundles"
    zink = root / "nvmtl/zink"
    zink.mkdir(parents=True)
    for name in sorted(names):
        shutil.copy(src / name, zink / name)
    shutil.copytree(src / bundle, root / bundle)
    for lib in sorted(zink.glob("*.dylib")):
        relocate(lib, "@loader_path")
    relocate(root / bundle / "Contents/MacOS/NVKZinkGLDriver", "@loader_path/../../../nvmtl/zink", root / bundle)
    for rec in records["components"].values():
        rec["files"] = {f: sha((root if f.startswith(bundle + "/") else zink) / f) for f in rec["files"]}
    native["files"] = {f: sha(zink / f) for f in native["files"]}
    native["renderer_source"] = "$PRIVATE_NVK/libvulkan_nouveau.dylib"
    native["commands"] = [[
        "-I$VULKAN_HEADERS" if word.startswith("-I") else
        "$REPO/nvk/native-macos/bridge.mm" if word.endswith("/bridge.mm") else
        "$ZINK/" + Path(word).name if word.endswith(".dylib") and not word.startswith(("@", "-")) else word
        for word in command] for command in native["commands"]]
    if args.reference_native:
        require(sha(args.reference_native) == "fe11d4e94fd6aa5a2bca49bb605d8179987278165e2b0da11af41194efc9106e",
                "Unexpected reference build record")
        reference = json.loads(args.reference_native.read_bytes())
        keys = set(reference) - {"commands", "renderer_source"}
        require(all(native[k] == reference[k] for k in keys), "Rebuilt frontend or renderer differs")
        native = reference
    icd = {"file_format_version": "1.0.0",
           "ICD": {"library_path": "./libnvk_renderer.dylib", "api_version": "1.4.363"}}
    for name, obj in [("NATIVE-BUILD.json", native), ("ZINK-BUILD.json", records), ("nvk_icd.json", icd)]:
        (zink / name).write_text(json.dumps(obj, indent=2) + "\n")
    (zink / "zink-source").mkdir()
    for folder, entries in [
        ("build", "build_zink.sh prepare_zink.py opengl_api.py build_cgl_zink.sh generate_cgl_dispatch.py "
                  "build_gld_bridge.sh generate_gld_forward.py build_zink_vulkan.py record_zink_runtime.py"),
        ("zink", "nvk_zink.c nvk_zink.h nvk_zink_private.h nvk_iosurface.c nvk_cgl.c nvk_cgl.h appkit.m "
                 "nvk_cgl_gld.h nvk_present.c nvk_present.h native_drawable.m native_drawable.h gld_bridge.c "
                 "meson.build mesa-zink-nvk.patch")]:
        for name in entries.split():
            shutil.copy(ROOT / folder / name, zink / "zink-source" / name)


if __name__ == "__main__":
    main()
