import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STOCK = "b40956b826e8cd3f4d40f028aa57a1ef48026c08ecab8fa8469a78c702ec4183"
URL = "https://github.com/dsk320/nvidia-macos-driver-nvk"
TAG = "v3.4.1-dsk-rc25"


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def files(root):
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            require(p.resolve(strict=True).is_relative_to(root), f"Unsupported link {p}")
        elif p.is_file():
            yield p


def sums(root):
    target = root / "SHA256SUMS"
    data = []
    for p in files(root):
        if p == target:
            continue
        rel = p.relative_to(root).as_posix()
        require(not re.search(r"[\\\r\n]", rel), "Filename requires escaping")
        data.append(f"{sha(p)}  ./{rel}\n")
    target.write_text("".join(data))


def copy(src, dst, mode=None):
    require(src.is_file() and not src.is_symlink(), f"Invalid source {src}")
    require(not dst.is_symlink(), f"Unexpected link {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    executable = (dst if dst.exists() else src).stat().st_mode & 0o111
    shutil.copyfile(src, dst)
    dst.chmod(mode or (0o755 if executable else 0o644))


def archive(root, out):
    def neutral(info):
        info.uid = info.gid = info.mtime = 0
        info.uname, info.gname, info.pax_headers = "root", "wheel", {}
        info.mode = 0o755 if info.isdir() or info.mode & 0o111 else 0o644
        return info

    with out.open("xb") as dst, gzip.GzipFile(filename="", fileobj=dst, mode="wb", mtime=0, compresslevel=6) as gz:
        with tarfile.open(mode="w|", fileobj=gz, format=tarfile.PAX_FORMAT) as tar:
            tar.add(root, arcname="pkgroot", filter=neutral)


def main():
    parser = argparse.ArgumentParser(description="Stage and verify a separate RC25 distribution on Intel macOS.")
    for name in ("base", "metal", "kernel", "runtime", "video", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--commit", required=True)
    a = parser.parse_args()
    require(os.geteuid() != 0 and sys.platform == "darwin", "Build as a regular user on macOS")
    require(re.fullmatch("[a-f0-9]{40}", a.commit), "Expected a full source commit")
    require(sha(a.base) == STOCK, "Wrong upstream archive")
    os.umask(0o022)
    a.output.mkdir()
    out = a.output.resolve()
    root = out / "pkgroot"
    call = subprocess.run
    call(["shasum", "-a", "256", "--strict", "-c", "rc25/RC25-SOURCE.sha256", "--quiet"], cwd=ROOT, check=True)
    excluded = ("pkgroot/Users", "pkgroot/Library/GPUBundles/nvmtl/wine")
    with tarfile.open(a.base, "r:gz") as tar:
        for m in tar:
            if any(m.name == prefix or m.name.startswith(prefix + "/") for prefix in excluded):
                continue
            require(m.name == "pkgroot" or m.name.startswith("pkgroot/"), "Unexpected upstream archive")
            tar.extract(m, out, filter="data")
    require(not (root / "Users").exists() and not (root / "Library/GPUBundles/nvmtl/wine").exists(), "Unexpected extra runtime")
    for item in ("15/NVAccel", "15/NVRM", "15/NVRMFB", "26/NVAccel"):
        version, name = item.split("/")
        kext = name + ".kext"
        src = a.kernel / version / kext
        destinations = []
        if version == "15":
            destinations.append(root / "Library/Extensions" / kext)
        if name == "NVAccel":
            destinations.append(root / "Library/NullMoth/kexts" / version / kext)
        names = ["Info.plist", "MacOS/" + name, "_CodeSignature/CodeResources"]
        for dst in destinations:
            for k in names:
                copy(src / "Contents" / k, dst / "Contents" / k)
    for version in ("15", "26"):
        sums(root / "Library/NullMoth/kexts" / version)
    gpu = root / "Library/GPUBundles"
    plugin = gpu / "NVMTLDriver.bundle"
    mac = plugin / "Contents/MacOS"
    for line in (HERE / "libs/libraries.sha256").read_text().splitlines():
        digest, name = line.split("  ", 1)
        src = a.runtime / "Library/GPUBundles" / name
        require(sha(src) == digest, f"Incorrect runtime input {name}")
        copy(src, gpu / name)
    copy(a.video, mac / "libnvencvt.dylib", 0o755)
    lib = "libnvmtl_translate.dylib"
    copy(a.metal / lib, mac / lib, 0o755)
    copy(a.metal / lib, gpu / "nvmtl" / lib, 0o755)
    copy(a.metal / "NVMTLDriver", mac / "NVMTLDriver", 0o755)
    call(["codesign", "--force", "--sign", "-", "--timestamp=none", plugin], check=True)
    copy(ROOT / "package/fw_fetch.sh", root / "fw_fetch.sh", 0o755)
    copy(HERE / "libs/preserve-wine.sh", root / "preserve-wine.sh", 0o755)
    copy(HERE / "Preflight.command", root / "Preflight.command", 0o755)
    call(["/usr/bin/patch", "-s", "-F", "0", "-p1", "-i", HERE / "installer.patch"], cwd=root, check=True)
    require(not list(root.rglob("*.orig")) and not list(root.rglob("*.rej")), "Unexpected patch output")
    copy(HERE / "INSTALL.md", root / "READ-ME.md", 0o644)
    copy(HERE / "RECOVERY.md", root / "RECOVERY.md", 0o644)
    copy(ROOT / "LICENSE", root / "licenses/RC25-LICENSE.txt", 0o644)
    copy(ROOT / "NOTICE", root / "licenses/RC25-NOTICE.txt", 0o644)
    copy(HERE / "DISTRIBUTION.md", root / "licenses/RC25.md", 0o644)
    meta = root / "PACKAGE-IDENTITY.json"
    info = json.loads(meta.read_bytes())
    info["upstream"] = {key: info[key] for key in ("repository", "source_commit", "release_tag")}
    info["upstream"]["archive_sha256"] = STOCK
    info.pop("detailed_build_record_sha256")
    info.pop("source_dirty")
    info.update(repository=URL, source_commit=a.commit, release_tag=TAG, prerelease=True,
                runtime_minimum_macos="15.8.4", supported_builds=["24H326"], native_cgl_macos_majors=["15"],
                firmware_bundled=False, optional_wine_bundled=False)
    info["optional_webkit_fixup"]["installation"] = "Manual only"
    for p in (*mac.glob("*.dylib"), gpu / "nvmtl" / lib, gpu / "nvmtl/libvulkan_nouveau.dylib"):
        info["components_sha256"][p.relative_to(root).as_posix()] = sha(p)
    for key in info["components_sha256"]:
        info["components_sha256"][key] = sha(root / key)
    meta.write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")
    for p in root.iterdir():
        if p.suffix in (".command", ".sh"):
            call(["/bin/bash", "-n", p], check=True)
    call([sys.executable, "-B", HERE / "libs/verify_runtime.py", root], check=True)
    sums(root)
    call(["/bin/bash", root / "Preflight.command"], check=True)
    call([sys.executable, "-B", HERE / "simulate.py", root], check=True)
    dest = out / f"DSK-RC25-{TAG}-macOS15-Intel.tar.gz"
    archive(root, dest)
    print(sha(dest), dest.name)


if __name__ == "__main__":
    main()
