"""Deterministic controls for differential failure reporting and reduction."""
from contextlib import redirect_stdout
import io
import importlib.util
import json
import shlex
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[2] / "scripts/test-random-c.py"
spec = importlib.util.spec_from_file_location("random_c", path)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RandomC(unittest.TestCase):
    def test_budget(self):
        calls = []
        source = b"a\nb\nc\nd\n"
        self.assertEqual(runner.reduce_lines(source, calls.append, 3), source)
        self.assertEqual(len(calls), 3)
        self.assertEqual(runner.reduce_lines(source, lambda x: b"b" in x, 20), b"b\n")

    def test_wrong_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def run(command, *args, **kwargs):
                if command[0] == sys.executable:
                    return 0, b"before\ntrigger\nafter\n"
                if str(command[0]).endswith("/bin/ack"):
                    return 0, b""
                if "reference" in str(command[0]):
                    return 0, b"good\n"
                if command[0] == "gcc":
                    return 0, b""
                source = Path(command[-1]).parent / "program.c"
                return (0, b"bad\n") if b"trigger" in source.read_bytes() else (1, b"")

            argv = [str(path), "--staging", tmp, "--output", tmp, "--count", "1",
                    "--platform", "linux386", "--flag=-DNAME=a b"]
            with patch.object(sys, "argv", argv), patch.object(runner, "run", run), \
                    patch.object(runner.shutil, "which", return_value="tool"):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(runner.main(), 1)
            report = json.loads((root / "report.json").read_text())
            self.assertEqual(report["levels"], list("01234"))
            self.assertEqual(report["coverage"]["calls"]["linux386"]["checks"], 5)
            first = report["failures"][0]
            self.assertEqual((first["expected"], first["actual"]), ("good\n", "bad\n"))
            self.assertEqual(Path(first["reduced"]).read_bytes(), b"trigger\n")
            original = (root / "1-c/program.c").read_bytes()
            self.assertIn(b"before", original)

            # Replay just the last failure, preserving the original evidence.
            replay = shlex.split(report["failures"][-1]["replay"])
            self.assertEqual(replay[:2], ["python3", "scripts/test-random-c.py"])
            with patch.object(sys, "argv", replay[1:]), patch.object(runner, "run", run), \
                    patch.object(runner.shutil, "which", return_value="tool"):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(runner.main(), 1)
            single = json.loads((root / "replay/report.json").read_text())
            self.assertEqual(single["checks"], 1)
            self.assertEqual(single["levels"], ["4"])
            self.assertEqual(list(single["coverage"]), ["mixed"])
            self.assertIn("-DNAME=a b", shlex.split(single["failures"][0]["command"]))
            self.assertEqual((root / "1-c/program.c").read_bytes(), original)
            self.assertEqual(json.loads((root / "report.json").read_text()), report)

    def test_incompatible_generator(self):
        argv = [str(path), "--staging", ".", "--platform", "linuxarm", "--generator", "avr"]
        with patch.object(sys, "argv", argv), patch.object(sys, "stderr", io.StringIO()) as err:
            with self.assertRaises(SystemExit):
                runner.main()
            self.assertIn("does not support", err.getvalue())


if __name__ == "__main__":
    unittest.main()
