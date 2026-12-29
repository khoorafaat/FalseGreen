"""Run a three-stage demo in a disposable consumer repo."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def run(root, *args, expected=0):
    result = subprocess.run(args, cwd=root)
    if result.returncode != expected:
        raise RuntimeError(f"{args} returned {result.returncode}, expected {expected}")


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    shutil.copytree(Path(__file__).resolve().parents[1] / ".chainguard", root / ".chainguard")
    shutil.copytree(Path(__file__).resolve().parents[1] / 'tools', root / 'tools')
    run(root, "git", "init", "-q")
    for stage, price, condition, test, check in [
        ("Broken discount, green test", "total", "(discount(100) == 90, 'wrong price')", 0, 1),
        ("Repair the test, expose the bug", "total", "discount(100) == 90, 'wrong price'", 1, 0),
        ("Apply the discount", "total * 9 // 10", "discount(100) == 90, 'wrong price'", 0, 0),
    ]:
        print(f"\n--- {stage} ---", flush=True)
        (root / "checkout.py").write_text(f"def discount(total):\n    return {price}\n\nassert {condition}\n")
        run(root, "git", "add", "checkout.py")
        run(root, sys.executable, "-I", "checkout.py", expected=test)
        print("Test:", "FAIL" if test else "PASS", flush=True)
        run(root, sys.executable, "-I", "tools/falsegreen.py", "--all", expected=check)
