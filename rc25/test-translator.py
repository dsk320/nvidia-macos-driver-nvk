import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
src = here.parent / "translator"
revision = "3d63d4d99e683f4c6f14a600fe942272b578659c"
legacy = {
    "argument_buffer_wrapped_resource", "declared_capabilities_are_needed",
    "deterministic_output", "live_module_scope_variables", "name_independence",
    "no_module_needs_a_geometry_stage", "nonwritable_covers_the_module",
    "reflection_access_covers_the_module", "reflection_covers_declared_bindings",
    "reflection_describes_each_resource_once", "reflection_describes_the_image_it_binds",
}
parser = argparse.ArgumentParser()
parser.add_argument("fixtures_repo", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
if os.geteuid() == 0:
    sys.exit("Use a regular account")
repo = args.fixtures_repo.resolve()
corpus = "crates/metal2vulkan-validation/fixtures/public"
base = repo / corpus
directory = args.output.resolve()
validator = shutil.which("spirv-val")
if not validator:
    sys.exit("Set PATH to include spirv-val")
git = ["git", "-C", repo]
if subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() != revision:
    sys.exit("Expected metal2vulkan validation checkout " + revision)
if subprocess.check_output(git + ["status", "--porcelain", "--", corpus]):
    sys.exit("Validation sources have local changes")
directory.mkdir()
env = dict(os.environ, METAL2VULKAN_SPIRV_VAL=validator)
env.setdefault("CARGO_TARGET_DIR", str(directory / "target"))
for k in ("NVMTL_NO_TIER2_FIXED", "NVMTL_NO_BINDLESS_ALL"):
    env.pop(k, None)
core = directory / "core"
shutil.copytree(src / "translator", core, ignore=shutil.ignore_patterns("target"))
shutil.copyfile(here / "translator-test.lock", core / "Cargo.lock")
shutil.copyfile(here / "rc25_default.rs", core / "tests/rc25_default.rs")
inputs = core / "validation/fixtures/public"
for item in sorted(base.glob("*.ll")):
    dst = inputs / item.name
    if not dst.exists():
        shutil.copyfile(item, dst)
digest = hashlib.sha256()
files = sorted(inputs.glob("*.ll"))
for item in files:
    digest.update(item.name.encode() + b"\0" + hashlib.sha256(item.read_bytes()).digest())
if len(files) != 340 or digest.hexdigest() != "97aeb99ee604c0b3e46348764ef052793dde48ec1a315764d879027778eb9b2b":
    sys.exit("Validation inputs differ from the RC25 run")
active = {f.stem for f in (core / "tests").glob("*.rs")}
if len(active) != 58 or not legacy < active:
    sys.exit("Unexpected integration test selection")
cargo = ["cargo", "test", "--offline", "--locked", "--release", "--target", "x86_64-apple-darwin",
         "-j", os.environ.get("JOBS", "4"), "--no-fail-fast"]


def suites(selection):
    return [item for name in sorted(selection) for item in ("--test", name)]


with tempfile.TemporaryDirectory(dir=directory) as tmp:
    env["TMPDIR"] = tmp + "/"
    subprocess.run(cargo, cwd=src / "wrapper", env=env, check=True)
    check = cargo + ["--features", "serde"]
    subprocess.run(check + ["--lib", "--bins"] + suites(active - legacy), cwd=core, env=env, check=True)
    subprocess.run(check + ["--doc"], cwd=core, env=env, check=True)
    compat = dict(env, NVMTL_NO_TIER2_FIXED="1", NVMTL_NO_BINDLESS_ALL="1")
    subprocess.run(check + suites(legacy), cwd=core, env=compat, check=True)
print("PASS native and fixed-layout compatibility tests")
