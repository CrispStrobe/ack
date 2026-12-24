#!/usr/bin/env python3
"""Check how scripts/target-matrix.py classifies skips, without an SDK."""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).with_name("target-matrix.py")
SPEC = importlib.util.spec_from_file_location("target_matrix", SCRIPT)
matrix = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(matrix)


def entry(name, shell):
    return {"name": name, "targets": [name], "requires": [],
            "cmd": ["sh", "-c", shell], "note": name}


class TargetMatrix(unittest.TestCase):
    def run_matrix(self, *entries):
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "receipt.json"
            argv = ["target-matrix.py", "--obj", directory, "--staging", directory,
                    "--receipt", str(receipt)]
            output = io.StringIO()
            with mock.patch.object(matrix, "PLATFORMS", list(entries)), \
                    mock.patch.object(sys, "argv", argv), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                status = matrix.main()
            return status, json.loads(receipt.read_text()), output.getvalue()

    def test_skip_exit_statuses(self):
        for code in (77, 78):
            with self.subTest(code=code):
                status, receipt, _ = self.run_matrix(
                    entry("absent", "echo 'skip: tool not found'; exit %d" % code))
                self.assertEqual(status, 0)
                self.assertEqual(receipt["counts"], {"PASS": 0, "FAIL": 0, "SKIP": 1})
                self.assertEqual(receipt["platforms"][0]["detail"], ["skip: tool not found"])

    def test_pass_reports_checks_the_suite_skipped(self):
        status, receipt, output = self.run_matrix(
            entry("partial", "echo 'PASS: avr8js'; echo 'skip: simavr not available'; "
                             "echo 'SKIP link         no GNU ld'"))
        row = receipt["platforms"][0]
        self.assertEqual(status, 0)
        self.assertEqual(row["status"], "PASS")
        self.assertEqual(row["skipped_checks"],
                         ["skip: simavr not available", "SKIP link         no GNU ld"])
        self.assertIn("skip: simavr not available", output)

    def test_complete_pass_and_failure(self):
        status, receipt, _ = self.run_matrix(
            entry("full", "echo 'PASS: both; nothing to skip'"),
            entry("broken", "echo 'skip: optional'; echo 'FAIL: wrong exit'; exit 1"))
        self.assertEqual(status, 1)
        self.assertEqual(receipt["counts"], {"PASS": 1, "FAIL": 1, "SKIP": 0})
        self.assertNotIn("skipped_checks", receipt["platforms"][0])

    def test_suites_exist(self):
        # A misspelled suite would be skipped on every host.
        for row in matrix.PLATFORMS:
            for path in row["requires"]:
                if not path.startswith(("{", ".obj")):  # built by CI
                    with self.subTest(row=row["name"], path=path):
                        self.assertTrue((SCRIPT.parents[1] / path).exists())


if __name__ == "__main__":
    unittest.main()
