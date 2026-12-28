import argparse
import os
import re
import sys
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("headers", type=Path)
args = parser.parse_args()
headers = args.headers.resolve()
if os.geteuid() == 0 or not (headers / "include/vulkan/vulkan.h").is_file():
    sys.exit("Use a regular account and the Vulkan-Headers checkout")
workflow = (root / ".github/workflows/tests.yml").read_text()
tests = re.findall(r"\btest_\w+\.(?:py|c)\b", workflow.split("Native rotation")[0])
if not tests or len(set(tests)) != len(tests):
    sys.exit("Unexpected host selection")
suite = [["tools/run_all_tests.py", "-j", "3", *tests],
         ["tools/rotation/native_modes_test.py"],
         ["tools/rotation/native_attributes_test.py"],
         ["tools/wine-nvk/test_provider_packages.py"]]
with tempfile.TemporaryDirectory() as scratch:
    d = Path(scratch).resolve()
    for name in ("home", "tmp", "cache"):
        (d / name).mkdir()
    (d / "home/Vulkan-Headers").symlink_to(headers, target_is_directory=True)
    env = dict(PATH=str(Path(sys.executable).parent) + ":/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin",
               LANG="en_US.UTF-8", HOME=str(d / "home"), TMPDIR=str(d / "tmp") + "/",
               CLANG_MODULE_CACHE_PATH=str(d / "cache"), PYTHONDONTWRITEBYTECODE="1",
               GIT_TERMINAL_PROMPT="0")
    failed = []
    for command in suite:
        print("Running", command[0], flush=True)
        result = subprocess.run([sys.executable, "-B", *command], cwd=root, env=env, timeout=1800)
        if result.returncode:
            failed.append(command[0])
    if failed:
        sys.exit("Failed: " + ", ".join(failed))
