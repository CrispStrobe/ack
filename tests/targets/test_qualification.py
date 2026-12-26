"""Negative controls for the qualification runners. No SDK or emulator needed."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import run as kit


class Qualification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.program = {"expect": kit.PROGRAMS / "c/hello42.expect"}

    def guest(self, code, marker=None, timeout=5):
        return kit.run_command([sys.executable, "-c", code], self.root, b"", timeout, marker)

    def test_bad_exit(self):
        for code in (0, 7):
            actual = self.guest(f"print(42); raise SystemExit({code})")
            result, _ = kit.compare(self.program, actual, {"exit_status": True}, False)
            self.assertEqual(result["status"], "failed" if code else "passed")

    def test_marker(self):
        for tail, status in [("pass", "failed"), ("import time; time.sleep(10)", "timeout"),
                             ("print('done', end='', flush=True)", "passed")]:
            actual = self.guest("print(42, flush=True); " + tail, "done", 2)
            result, _ = kit.compare(self.program, actual,
                {"console": {"read_until": "done", "strip": ["done$"]}}, False)
            self.assertEqual(result["status"], status)
            self.assertIsNotNone(actual["exitCode"])

    def test_dos_failure(self):
        actual = dict(stdout=b"42\n", timedOut=False, dosStatus="failed", exitCode=0)
        self.assertEqual(kit.compare(self.program, actual, {}, False)[0]["status"], "failed")

    def test_no_programs(self):
        for path in ["bin/ack", "lib/ack/em_int"]:
            file = self.root / path
            file.parent.mkdir(parents=True)
            file.touch()
        for name in ("typo", "basic/hello42"):
            result = subprocess.run([sys.executable, kit.__file__, "--staging", self.root,
                "--platform", "em44", "--program", name, "--output", self.root],
                capture_output=True)
            self.assertNotEqual(result.returncode, 0)
        (self.root / "lib/ack/em_int").unlink()
        self.assertNotEqual(kit.main(["--staging", str(self.root), "--platform", "em44",
                                     "--output", str(self.root)]), 0)
        self.assertTrue(json.loads((self.root / "em44.json").read_text())["reason"])

    def test_arm_empty_filter(self):
        r = subprocess.run([sys.executable, kit.ROOT / "mach/arm/tests/run.py",
            "--ack", self.root / "ack", "--output", self.root, "--only", "wide",
            "--no-long-long"], capture_output=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
