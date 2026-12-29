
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
        result = subprocess.run(
            [sys.executable, "-I", SCRIPT, *args],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            status,
            result.stderr + result.stdout,
        )
        return result.stdout

    def test_empty(self):
        self.assertIn("0 Python", self.scan(0))

    def test_rules(self):
        self.write(
            "raise Exception()\n"
            "assert (ok, 'why')\n"
            "self.assertTrue(ok or 'why')\n"
            "self.assertIsNotNone(x == y)"
        )
        out = self.scan(1)

        for n, rule in enumerate(["FG01", "FG02", "FG03"], 2):
            self.assertIn(
                f"file=test cart.py,line={n},title=FalseGreen {rule}",
                out,
            )

    def test_valid(self):
        self.write(
            "assert ok, 'why'\n"
            "assert (x, y) == expected\n"
            "assert x or y\n"
            "assert [*xs]"
        )
        self.scan(0)

    def test_baseline(self):
        self.write("assert True")
        self.git(
            "-c", "user.name=Fixture",
            "-c", "user.email=test@example.invalid",
            "commit", "-qm", "base",
        )

        self.write("# moved\nassert True")
        self.scan(0, "--base", "HEAD")

        self.write("assert True\nassert True")
        self.assertIn("1 finding", self.scan(1, "--base", "HEAD"))

    def test_syntax(self):
        self.write("assert (")
        self.scan(2)

    def test_missing_base(self):
        self.scan(2, "--base", "missing")

    def test_limit(self):
        self.write("assert True\n" * 55)
        self.assertEqual(self.scan(1).count("::error "), 50)

    def test_missing_mock_call(self):
        self.write(
            "from unittest.mock import Mock as Spy\n"
            "def test_mail():\n"
            "    send = Spy()\n"
            "    send.assert_called_once"
        )
        self.assertIn("line=4,title=FalseGreen FG04", self.scan(1))

    def test_mock_module(self):
        self.write(
            "import unittest.mock as m\n"
            "notify = m.AsyncMock()\n"
            "notify.assert_awaited_once"
        )
        self.assertIn("FG04", self.scan(1))

    def test_real_calls_and_unrelated_methods(self):
        self.write("""from unittest import mock
send = mock.MagicMock()
send.assert_called_once()
callback = send.assert_called_once
send = Other()
send.assert_called_once
def test_shadow(mock):
    obj = mock.Mock()
    obj.assert_not_called
""")
        self.scan(0)

    def test_mock_binding_change(self):
        self.write(
            "from unittest.mock import Mock\n"
            "x = Other()\n"
            "x.assert_called"
        )
        self.git(
            "-c", "user.name=Fixture",
            "-c", "user.email=test@example.invalid",
            "commit", "-qm", "base",
        )

        self.write(
            "from unittest.mock import Mock\n"
            "x = Mock()\n"
            "x.assert_called"
        )
        self.assertIn("FG04", self.scan(1, "--base", "HEAD"))

    def test_unchanged_files_skipped(self):
        self.write("assert (")
        self.git(
            "-c", "user.name=Fixture",
            "-c", "user.email=test@example.invalid",
            "commit", "-qm", "base",
        )
        self.assertIn("0 Python", self.scan(0, "--base", "HEAD"))

    def test_workflow_is_portable(self):
        import runpy
        import textwrap

        workflow = (
            SCRIPT.parents[1] / ".chainguard/ci.yaml"
        ).read_text(encoding="utf8")

        self.assertEqual(
            workflow,
            runpy.run_path(
                str(SCRIPT.with_name("build_check.py"))
            )["render"](),
        )

        source = textwrap.dedent(
            workflow.split("<<'FALSEGREEN_PY'\n")[1]
            .split("\n      FALSEGREEN_PY")[0]
        )

        self.write("assert True")

        env = os.environ.copy()
        env.pop("CHAINGUARD_BASE_REVISION", None)

        result = subprocess.run(
            [sys.executable, "-I", "-"],
            input=source,
            text=True,
            capture_output=True,
            cwd=self.root,
            env=env,
        )

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("FG01", result.stdout)

    def test_assertion_weakening(self):
        original_code = """
def test_price():
    price = 100
    assert price == 100
"""
        self.write(original_code)

        self.git(
            "-c", "user.name=Fixture",
            "-c", "user.email=test@example.invalid",
            "commit", "-qm", "base",
        )

        modified_code = """
def test_price():
    price = 100
    assert price is not None
"""
        self.write(modified_code)

        output = self.scan(1, "--base", "HEAD")
        self.assertIn("FG05", output)

    def test_assertion_not_weakened(self):
        original_code = """
def test_price():
    price = 100
    assert price == 100
"""
        self.write(original_code)

        self.git(
            "-c", "user.name=Fixture",
            "-c", "user.email=test@example.invalid",
            "commit", "-qm", "base",
        )

        modified_code = """
def test_price():
    price = 100
    assert price == 100
"""
        self.write(modified_code)

        output = self.scan(0, "--base", "HEAD")
        self.assertNotIn("FG05", output)


if __name__ == "__main__":
    unittest.main()
