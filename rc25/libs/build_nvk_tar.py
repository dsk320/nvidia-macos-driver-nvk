#!/usr/bin/env python3
import argparse
import hashlib
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build/build_nvk.sh"
MESA_SHA = "a517285df253e605b5f5cb3ed600c2b2d44540e32ce46aa118d244bec89b103d"
MESA_ID = "959338a325b2ef29977b68cd67fd34df39a97093"
PATCHES = {"main": "nvk-rc12-nir nvk-binary-fence-sleep", "zink": ""}


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit("Unexpected NVK build recipe, check the source revision")
    return text.replace(old, new)


def main():
    p = argparse.ArgumentParser(description="Re-use the fork's exact NVK build with a pinned distribution archive.")
    p.add_argument("variant", choices=PATCHES)
    p.add_argument("archive", type=Path, help="mesa-26.3.2.tar.xz")
    p.add_argument("headers", type=Path, help="unmodified OGKM 610.57.04 directory")
    p.add_argument("output", type=Path, help="new directory")
    p.add_argument("--prepare-only", action="store_true", help="verify archive and apply patches only")
    args = p.parse_args()
    archive = args.archive.resolve(strict=True)
    headers = args.headers.resolve(strict=True)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != MESA_SHA:
        raise SystemExit("Mesa archive checksum mismatch")
    if (ROOT / "nvk/MESA_BASE").read_text().strip() != MESA_ID:
        raise SystemExit("Unexpected Mesa base")
    if not headers.is_dir():
        raise SystemExit("Expected a directory of NVIDIA sources")
    script = BUILD.read_text()
    script = replace_once(script, 'git -C "$MESA_GIT" cat-file -e "$BASE^{commit}"', ':')
    script = replace_once(script, 'git -C "$MESA_GIT" rev-parse "$BASE^{commit}"', 'echo "$BASE"')
    script = replace_once(script, 'git -C "$MESA_GIT" archive "$BASE" | tar -x -C "$S"',
                          'tar -xJf "$MESA_GIT" -C "$S" --strip-components 1')
    script = replace_once(script, 'rm -rf "$S" "$OUT/ogkm"; mkdir -p "$S"', 'mkdir "$S"')
    script = replace_once(script, '# mesa_clc and vtn_bindgen2 precompile',
                          ('exit 0\n' if args.prepare_only else '') + '# mesa_clc and vtn_bindgen2 precompile')
    args.output.mkdir(parents=True, exist_ok=False)
    out = args.output.resolve()
    env = dict(os.environ, NVK_EXTRA_PATCHES=PATCHES[args.variant], PYTHONDONTWRITEBYTECODE="1")
    subprocess.run(["/bin/bash", "-c", script, BUILD, archive, headers, out, "3.1"],
                   env=env, check=True)
    if args.prepare_only:
        return
    lib = out / "libvulkan_nouveau.dylib"
    subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", lib], check=True)
    subprocess.run(["codesign", "--verify", "--strict", lib], check=True)
    symbols = subprocess.check_output(["nm", "-gj", lib]).splitlines()
    (out / "libvulkan_nouveau.dylib.syms").write_bytes(b"\n".join(sorted(symbols)) + b"\n")
    print(hashlib.sha256(lib.read_bytes()).hexdigest(), lib)


if __name__ == "__main__":
    main()
