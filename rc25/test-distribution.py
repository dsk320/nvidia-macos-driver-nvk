import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

p = argparse.ArgumentParser(description="Extract a trusted RC25 archive and test without sudo or installing.")
p.add_argument("archive", type=Path)
p.add_argument("commit")
args = p.parse_args()
if os.geteuid() == 0:
    sys.exit("Use a regular account")
here = Path(__file__).resolve().parent


def require(ok, text):
    if not ok:
        raise SystemExit(text)


def expect_failure(cmd, token):
    result = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, input="CANCEL\n")
    require(result.returncode != 0 and token in result.stdout, "Unexpected outcome " + result.stdout[-400:])


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve() / "pkgroot"
    with tarfile.open(args.archive, "r:gz") as package:
        names = set()
        for f in package:
            require(f.name.startswith("pkgroot/") or f.name == "pkgroot", "Invalid root")
            require(f.name not in names and f.uid == 0 and f.gid == 0, "Duplicate path or leaked UID")
            require(not f.mode & 0o6022 and not f.isdev() and not f.islnk(), "Unsafe mode or file type")
            require(not f.name.endswith((".run", ".pdb", ".log", ".DS_Store")) and (not f.name.endswith(".bin") or f.name.startswith("pkgroot/Library/GPUBundles/NVMTLDriver.bundle/Contents/Resources/sass/")), "Unexpected payload")
            names.add(f.name)
            package.extract(f, tmp, filter="data")
    require(not (root / "Users").exists(), "Unexpected firmware tree")
    require(not (root / "Library/GPUBundles/nvmtl/wine").exists(), "Unexpected Wine files")
    meta = json.loads((root / "PACKAGE-IDENTITY.json").read_text())
    require(meta["source_commit"] == args.commit and meta["prerelease"], "Wrong source identity")
    for name, expected in meta["components_sha256"].items():
        require(hashlib.sha256((root / name).read_bytes()).hexdigest() == expected, "Component " + name)
    preflight = ["/bin/bash", root / "Preflight.command"]
    subprocess.run(preflight, check=True)
    for test in ("libs/verify_runtime.py", "simulate.py"):
        subprocess.run([sys.executable, "-B", here / test, root], check=True)
    for entry in ("Install.command", "Uninstall.command"):
        script = (root / entry).read_text()
        require(script.index("IFS= read -r answer") < script.index("exec "), "Missing confirmation")
        guard = script.split('if [ "$(id -u)"', 1)[0]
        require("sudo" not in guard and "exec " not in guard, "Unexpected privileged branch")
        local = Path(tmp) / "guard"
        local.write_text(guard.replace('HERE=$(cd "$(dirname "$0")" && pwd)', 'HERE="$1"'))
        expect_failure(["/bin/bash", local, root], "Cancelled")
    installer = (root / "install.sh").read_text()
    require("kext_load_history_v3" not in installer and "WEBKIT_CHOICE=manual" in installer, "Policy checks")
    require(installer.index('bash "$HERE/fw_fetch.sh"') < installer.index('BK=$(mktemp'), "Firmware order")
    extra = root / "unlisted"
    extra.write_text("test")
    expect_failure(preflight, "does not list")
    extra.unlink()
    with (root / "fw_fetch.sh").open("ab") as f:
        f.write(b"\n")
    expect_failure(preflight, "FAILED")
    print("PASS archive, confirmation cancellation, extra file and altered firmware helper rejection")
