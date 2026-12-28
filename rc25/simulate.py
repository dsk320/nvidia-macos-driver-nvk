import argparse
import hashlib
import os
import plistlib
import re
import shutil
import tempfile
from pathlib import Path


EXT = Path("Library/Extensions")
GPU = Path("Library/GPUBundles")
HOME = Path("Library/NullMoth")
CACHE = HOME / "kexts"
ACCEL = CACHE / "15/NVAccel.kext"
KEXTS = ("NVRM", "NVAccel", "NVRMFB", "NVRMAGDC")
BUNDLES = ("NVMTLDriver.bundle", "nvmtl", "NVKZinkGLDriver.bundle", "nvmtl-allow.txt")
LEGACY = GPU / "NVIDIAShared.bundle"
OS = HOME / "os-major"
VERSION = HOME / "driver-version"
LICENSES = HOME / "licenses"
EXTENSIONS = tuple(EXT / (k + ".kext") for k in KEXTS)
GRAPHICS = tuple(GPU / name for name in BUNDLES) + (LEGACY,)
SOURCES = {p: p for p in EXTENSIONS + GRAPHICS[:-1] + (CACHE,)}
SOURCES[EXT / "NVAccel.kext"] = ACCEL
SOURCES[LICENSES] = Path("licenses")


def require(cond, message):
    if not cond:
        raise ValueError(message)


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            sha.update(block)
    return sha.hexdigest()


def snapshot(root):
    result = {}
    for path in [root] + (list(root.rglob("*")) if root.is_dir() else []):
        name = path.relative_to(root)
        if path.is_symlink():
            target = os.readlink(path)
            require("/" not in target and target not in (".", ".."), "Nonlocal symlink")
            require(path.resolve(strict=True).parent == path.parent and path.is_file(), "Bad link")
            result[name] = ("link", target)
        elif path.is_dir():
            result[name] = ("dir", "")
        else:
            require(path.is_file(), "Missing or special payload entry: " + str(name))
            result[name] = ("file", digest(path))
    return result


def inspect_package(pkg):
    for name in list(SOURCES.values()) + [Path(x) for x in ("VERSION", "install.sh", "uninstall.sh")]:
        path = pkg / name
        require(path.resolve(strict=True) == path, "Unexpected redirect: " + str(name))
    for name, marker in (("install.sh", "rollback_install()"), ("uninstall.sh", "rollback_removal()")):
        path = pkg / name
        require(path.is_file(), "Missing script")
        text = path.read_text(encoding="utf-8")
        terms = KEXTS + BUNDLES + (marker, LEGACY.name, "/Library/NullMoth/kexts", "/Library/NullMoth/licenses")
        if name == "install.sh":
            terms += ("kpath()", "NVAccel.kext", "os-major", "driver-version")
        require(all(word in text for word in terms), "Review changed file selection in " + name)
    require((pkg / "VERSION").is_file(), "Missing version")
    version = re.sub("[^0-9.]", "", (pkg / "VERSION").read_text().splitlines()[0])
    require(version and version != ".", "Missing numeric version")
    entries = {}
    for dest, src in SOURCES.items():
        if dest == GPU / "nvmtl-allow.txt":
            require((pkg / src).is_file(), "Missing allow list")
        else:
            require((pkg / src).is_dir(), "Missing directory: " + str(src))
        entries[dest] = snapshot(pkg / src)
        require(any(t == "file" for t, _ in entries[dest].values()), "Empty component")
    for k in KEXTS:
        path = pkg / SOURCES[EXT / (k + ".kext")] / "Contents"
        require((path / "MacOS" / k).is_file(), "Missing " + k)
        info = plistlib.loads((path / "Info.plist").read_bytes())
        require(info["CFBundleExecutable"] == k, "Bundle mismatch: " + k)
        if k == "NVAccel":
            require(info["IOKitPersonalities"][k]["IOGLBundleName"] == "NVKZinkGLDriver", "GL mismatch")
    require((pkg / GPU / "nvmtl/libnvmtl_translate.dylib").is_file(), "No translator")
    removal = (pkg / "uninstall.sh").read_text(encoding="utf-8")
    backup = removal.split("REMOVING=1", 1)[0].split("rollback_removal()", 1)[1].split("\n}", 1)[-1]
    rollback = removal.split("rollback_removal()", 1)[1].split("\n}", 1)[0]
    save = "/Library/NullMoth/licenses" in backup
    restore = "$RB/licenses" in rollback and "/Library/NullMoth/licenses" in rollback
    require(save == restore, "Incomplete license rollback wiring")
    return entries, version, save and restore


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data, encoding="utf-8")


def remove(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def cache_checksums(cache):
    for target in ("15", "26"):
        base = cache / target
        if target == "26" and not base.exists():
            continue
        require(base.is_dir() and not base.is_symlink(), "Bad cache folder")
        kext = base / "NVAccel.kext"
        require((kext / "Contents/MacOS/NVAccel").is_file(), "Missing cached NVAccel")
        files = sorted(p for p in kext.rglob("*") if p.is_file() and not p.is_symlink())
        text = "".join(digest(p) + "  " + str(p.relative_to(base)) + "\n" for p in files)
        require(not (base / "SHA256SUMS").is_symlink(), "Redirected cache manifest")
        write(base / "SHA256SUMS", text)


class InjectedFault(Exception):
    pass


def model(root, pkg, version, uninstall=False, fault=None):
    steps = EXTENSIONS + GRAPHICS + (CACHE, LICENSES, VERSION, OS) if uninstall else (
        EXTENSIONS + (CACHE, OS) + GRAPHICS + (LICENSES, VERSION))
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        moved = []
        try:
            for name in steps:
                dest = root / name
                old = Path(tmp) / name
                if dest.exists():
                    old.parent.mkdir(parents=True, exist_ok=True)
                    dest.rename(old)
                moved.append(name)
                if not uninstall and name != LEGACY:
                    if name in (OS, VERSION):
                        write(dest, ("15" if name == OS else version) + "\n")
                    else:
                        source = pkg / SOURCES[name]
                        if source.is_dir():
                            shutil.copytree(source, dest, symlinks=True)
                        else:
                            shutil.copy2(source, dest)
                        if name == CACHE:
                            cache_checksums(dest)
                        if name == GPU / "nvmtl":
                            for sub in ("aircache", "spvcache"):
                                (dest / sub).mkdir(exist_ok=True)
                if name == fault:
                    raise InjectedFault
        except Exception:
            for name in reversed(moved):
                remove(root / name)
                old = Path(tmp) / name
                if old.exists():
                    old.rename(root / name)
            raise


def exercise(pkg):
    entries, version, license_rollback = inspect_package(pkg)
    with tempfile.TemporaryDirectory(prefix="rc25-file-model-") as tmp:
        root = Path(tmp).resolve() / "virtual"
        for name in (EXT / "Other.kext/keep", GPU / "Other.bundle/keep", HOME / "backup-previous/keep"):
            write(root / name, "untouched\n")
        clean = snapshot(root)

        def check_fault(label, fault, uninstall=False):
            before = snapshot(root)
            try:
                model(root, pkg, version, uninstall=uninstall, fault=fault)
            except InjectedFault:
                require(snapshot(root) == before, label + " rollback mismatch")
                print("PASS", label, "rollback after", fault.name)
            else:
                raise ValueError("Missing fault: " + label)

        check_fault("fresh install", EXTENSIONS[-1])
        model(root, pkg, version)
        installed = snapshot(root)
        for dest, files in entries.items():
            actual = snapshot(root / dest)
            for name, fingerprint in files.items():
                if dest == CACHE and name.name == "SHA256SUMS":
                    continue
                require(actual.get(name) == fingerprint, "Installed component mismatch: " + str(dest / name))
        for target in ("15", "26"):
            base = root / CACHE / target
            if not base.exists():
                continue
            records = (base / "SHA256SUMS").read_text().splitlines()
            expected = {d + "  " + str(path) for path, (kind, d) in snapshot(base).items()
                        if kind == "file" and path.parts[0] == "NVAccel.kext"}
            require(expected and sorted(expected) == sorted(records), "Bad cache manifest")
        require((root / OS).read_text() == "15\n", "OS mismatch")
        require((root / VERSION).read_text() == version + "\n", "Version mismatch")
        require(all(installed.get(key) == value for key, value in clean.items()), "Unrelated file changed")
        print("PASS macOS 15 file mapping, cached kext manifests, GPU bundles, licenses and version records")
        for name in list(SOURCES) + [LEGACY, OS, VERSION]:
            dest = root / name
            if dest.is_dir() or name == LEGACY:
                dest = dest / "previous-build"
            write(dest, "old\n")
        check_fault("upgrade", OS)
        check_fault("upgrade", LEGACY)
        model(root, pkg, version)
        require(snapshot(root) == installed, "Stale files after upgrade")
        print("PASS upgrade, including removal of stale and legacy bundle files")
        check_fault("uninstall", GRAPHICS[-2], uninstall=True)
        if license_rollback:
            check_fault("uninstall including licenses", VERSION, uninstall=True)
        else:
            print("SKIP uninstall license rollback. No backup and restore pair in the supplied script.")
        model(root, pkg, version, uninstall=True)
        require(snapshot(root) == clean, "Residual managed files or unrelated data loss")
        print("PASS uninstall, unrelated files and prior backups preserved")


if __name__ == "__main__":
    if os.geteuid() == 0 or os.getuid() == 0:
        raise SystemExit("Refusing root. Use an ordinary account.")
    parser = argparse.ArgumentParser(description="Simulate RC25 file transactions in a disposable directory.")
    parser.add_argument("pkgroot", type=Path)
    args = parser.parse_args()
    print("File transaction model only. Installer scripts are read as text and never executed.")
    print("Excludes firmware, optional modules, user settings, ownership, kernel collections and actual boot.")
    try:
        exercise(args.pkgroot.resolve(strict=True))
    except (OSError, ValueError, KeyError, IndexError, RuntimeError, plistlib.InvalidFileException) as error:
        raise SystemExit("FAIL " + str(error)) from None
