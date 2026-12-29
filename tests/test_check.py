import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/falsegreen.py"


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True)

    def write(self, code):
        (self.root / "test cart.py").write_text(code)
        self.git("add", ".")

    def scan(self, status, *args):
        env = os.environ.copy()
        env.pop("CHAINGUARD_BASE_REVISION", None)
        result = subprocess.run([sys.executable, "-I", SCRIPT, *args], cwd=self.root,
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        return result.stdout

    def test_empty(self):
        self.assertIn("0 Python", self.scan(0))

    def test_rules(self):
        self.write("raise Exception()\nassert (ok, 'why')\nself.assertTrue(ok or 'why')\nself.assertIsNotNone(x == y)")
        out = self.scan(1)
        for n, rule in enumerate(["FG01", "FG02", "FG03"], 2):
            self.assertIn(f"file=test cart.py,line={n},title=FalseGreen {rule}", out)

    def test_valid(self):
        self.write("assert ok, 'why'\nassert (x, y) == expected\nassert x or y\nassert [*xs]")
        self.scan(0)

    def test_baseline(self):
        self.write("assert True")
        self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")
        self.write("# moved\nassert True")
        self.scan(0, "--base", "HEAD")
        self.write("assert True\nassert True")
        self.assertIn("1 findings", self.scan(1, "--base", "HEAD"))

    def test_syntax(self):
        self.write("assert (")
        self.scan(2)

    def test_missing_base(self):
        self.scan(2, "--base", "missing")

    def test_limit(self):
        self.write("assert True\n" * 55)
        self.assertEqual(self.scan(1).count("::error "), 50)
