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

    def test_eater_completion(self):
        spec = json.loads(kit.CONFIG.read_text())["platforms"]["eater65c02"]
        data = dict(eot=True, cycles=60955, ramBytes=1130, heapEnd=1536,
                    hardwareStackBytes=21, softwareStackBytes=72)

        def check(payload, code=0, stdout=b"42\n"):
            actual = dict(stdout=stdout, stderr=payload, exitCode=code, timedOut=False)
            actual["boardMetrics"] = kit.eater_metrics(actual)
            return kit.compare(self.program, actual, spec, False)[0]["status"]

        valid = json.dumps(data).encode()
        self.assertEqual(check(valid), "passed")
        self.assertEqual(check(valid, code=1), "failed")
        for text in (b"42", b"42\r\n", b"42\n "):
            self.assertEqual(check(valid, stdout=text), "failed")
        for payload in (b"", b"{}", b"[]", b"timed out"):
            self.assertEqual(check(payload), "failed")
        for key, value in (("eot", False), ("cycles", True), ("ramBytes", 16385),
                           ("hardwareStackBytes", 257), ("softwareStackBytes", 16384)):
            self.assertEqual(check(json.dumps({**data, key: value}).encode()), "failed")

    def test_eater_missing_board(self):
        for path in ["bin/ack", "bin/a65lod", "share/ack/descr/eater65c02"]:
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        result = kit.main(["--staging", str(self.root), "--platform", "eater65c02",
                           "--bw-board", str(self.root), "--output", str(self.root)])
        self.assertNotEqual(result, 0)
        receipt = json.loads((self.root / "eater65c02.json").read_text())
        self.assertIn("m6502-machine.js", receipt["reason"])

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
