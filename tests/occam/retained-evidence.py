#!/usr/bin/env python3
"""Corrupt a real Occam receipt to check independent evidence rejection.

Run test-occam-runtime.py first. These controls replay/corrupt its copied bytes;
they do not fabricate target execution or count replay as another execution.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("occam_evidence", ROOT / "scripts/occam_runtime_evidence.py")
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)
RECEIPT = None


class RetainedEvidenceControls(unittest.TestCase):
    def replay(self, mutation=None):
        with tempfile.TemporaryDirectory(prefix="ack-occam-evidence-") as temporary:
            output = Path(temporary) / "retained"
            shutil.copytree(RECEIPT, output)
            path = output / "qualification.json"
            receipt = json.loads(path.read_text())
            if mutation:
                mutation(receipt, output)
                path.write_text(json.dumps(receipt))
            return gate.verify_receipt(output, source_root=ROOT)

    def reject(self, mutation, message):
        with self.assertRaisesRegex(RuntimeError, message):
            self.replay(mutation)

    @staticmethod
    def row(receipt, name, opt=0):
        return next(row for row in receipt["results"] if row["case"] == name and row["optimization"] == opt)

    def test_original_real_receipt_replays(self):
        checked = self.replay()
        self.assertEqual(checked["files"], 2)
        self.assertGreaterEqual(checked["executions"], 30)

    def test_legacy_observations_cannot_claim_retained_evidence(self):
        self.reject(lambda receipt, _: receipt.pop("retained_evidence_version"), "evidence version")

    def test_runtime_diagnostic_must_be_actual_bytes(self):
        for value in (None, "", b"invented diagnostic".hex()):
            def mutate(receipt, _, value=value):
                row = self.row(receipt, "bounds")
                if value is None:
                    row.pop("stderr_hex")
                else:
                    row["stderr_hex"] = value
                    if value:
                        row["diagnostic"] = "invented diagnostic"
            with self.subTest(value=value):
                self.reject(mutate, "stderr|actual runtime diagnostic")

    def test_compile_diagnostic_must_be_actual_bytes(self):
        for value in (None, "", b"invented diagnostic".hex()):
            def mutate(receipt, _, value=value):
                row = self.row(receipt, "syntax")
                if value is None:
                    row["compile"].pop("stderr_hex")
                else:
                    row["compile"]["stderr_hex"] = value
                    if value:
                        row["diagnostic"] = "invented diagnostic"
            with self.subTest(value=value):
                self.reject(mutate, "stderr|actual compiler diagnostic")

    def test_compiler_streams_exit_and_command_cannot_be_omitted(self):
        for field in ("command", "returncode", "stdout_hex", "stderr_hex"):
            with self.subTest(field=field):
                self.reject(lambda receipt, _, field=field: self.row(receipt, "hello")["compile"].pop(field),
                            "missing")

    def test_observed_exits_and_positive_output_must_match(self):
        for name, field, value in (("hello", "returncode", 7), ("hello", "stdout_hex", b"wrong\n".hex()),
                                   ("hello", "stderr_hex", b"unexpected".hex()), ("bounds", "returncode", 0)):
            with self.subTest(name=name, field=field):
                self.reject(lambda receipt, _, name=name, field=field, value=value:
                            self.row(receipt, name).__setitem__(field, value), "wrong execution|runtime diagnostic")
        for name, value in (("hello", 7), ("syntax", 0), ("syntax", 128)):
            with self.subTest(compiler=name, exit=value):
                self.reject(lambda receipt, _, name=name, value=value:
                            self.row(receipt, name)["compile"].__setitem__("returncode", value),
                            "compilation did not succeed|compiler diagnostic")

    def test_commands_bind_target_optimization_and_output(self):
        for index, value in ((1, "-mother"), (2, "-O6"), (-2, "/elsewhere/another.exe")):
            with self.subTest(index=index):
                self.reject(lambda receipt, _, index=index, value=value:
                            self.row(receipt, "hello")["compile"]["command"].__setitem__(index, value),
                            "compiler command|compiler output")
        self.reject(lambda receipt, _: self.row(receipt, "hello")["command"].__setitem__(-1, "/tmp/wrong.exe"),
                    "execution command")
        for name in ("hello", "syntax"):
            with self.subTest(extra_flag=name):
                self.reject(lambda receipt, _, name=name:
                            self.row(receipt, name)["compile"]["command"].insert(3, "-DALTERED=1"),
                            "unexpected compiler flags")
        self.reject(lambda receipt, _: self.row(receipt, "syntax")["compile"]["command"].__setitem__(-1, "/tmp/another.ocm"),
                    "wrong rejection compiler source")

    def test_original_locations_bind_same_basename_paths_and_runner(self):
        for nested, index, value, message in (
                (False, -1, "/unrelated/hello-O0.exe", "execution command"),
                (False, 0, "/usr/bin/false", "execution command"),
                (True, 0, "/unrelated/ack", "compiler command"),
                (True, -1, "/unrelated/hello.ocm", "compiler source"),
                (True, -2, "/unrelated/hello-O0.exe", "compiler output")):
            def mutate(receipt, _, nested=nested, index=index, value=value):
                row = self.row(receipt, "hello")
                (row["compile"] if nested else row)["command"][index] = value
            with self.subTest(nested=nested, index=index):
                self.reject(mutate, message)
        self.reject(lambda receipt, _: self.row(receipt, "syntax")["compile"]["command"].__setitem__(-1, "/unrelated/reject-syntax.ocm"),
                    "wrong rejection compiler source")
        for field in ("compiler_path", "emulator_path", "source_root", "output_root"):
            with self.subTest(missing_location=field):
                self.reject(lambda receipt, _, field=field: receipt.pop(field), "original location")

    def test_file_roundtrip_requires_distinct_retained_bytes(self):
        def missing(receipt, output):
            (output / self.row(receipt, "files")["file_output"]["path"]).unlink()
        self.reject(missing, "missing or unsafe retained file")
        for rehash in (False, True):
            def changed(receipt, output, rehash=rehash):
                file = self.row(receipt, "files")["file_output"]
                (output / file["path"]).write_bytes(b"\x00\xfeA\n")
                if rehash:
                    file["sha256"] = hashlib.sha256(b"\x00\xfeA\n").hexdigest()
            with self.subTest(rehash=rehash):
                self.reject(changed, "wrong actual file roundtrip bytes")
        self.reject(lambda receipt, _: self.row(receipt, "files")["file_output"].__setitem__("path", "files-O1.roundtrip.bin"),
                    "distinct file artifact")

    def test_binary_and_source_bytes_are_required(self):
        for field in ("binary", "source_file"):
            for remove in (False, True):
                def mutate(receipt, output, field=field, remove=remove):
                    path = output / self.row(receipt, "hello")[field]
                    if remove:
                        path.unlink()
                    else:
                        path.write_bytes(path.read_bytes() + b"changed")
                with self.subTest(field=field, remove=remove):
                    self.reject(mutate, "missing or unsafe|hash differs")

    def test_rehashed_wrong_sources_are_not_an_oracle(self):
        for name in ("hello", "syntax"):
            def mutate(receipt, output, name=name):
                row = self.row(receipt, name)
                source = output / row["source_file"]
                data = source.read_bytes() + b"-- altered\n"
                source.write_bytes(data)
                row["source_sha256"] = hashlib.sha256(data).hexdigest()
            with self.subTest(name=name):
                self.reject(mutate, "source differs|rejection source differs")

    def test_omitted_duplicate_and_relabelled_cases_are_rejected(self):
        self.reject(lambda receipt, _: receipt["results"].pop(), "fixture membership")
        self.reject(lambda receipt, _: receipt["results"].append(receipt["results"][0]), "fixture membership")
        self.reject(lambda receipt, _: self.row(receipt, "bounds").__setitem__("kind", "execution"), "fixture membership")

    def test_retained_paths_cannot_escape_the_bundle(self):
        for path in ("../outside.ocm", "/tmp/outside.ocm"):
            with self.subTest(path=path):
                self.reject(lambda receipt, _, path=path: self.row(receipt, "hello").__setitem__("source_file", path),
                            "unsafe retained path")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="real output from test-occam-runtime.py")
    args = parser.parse_args()
    RECEIPT = args.output.resolve()
    if not (RECEIPT / "qualification.json").is_file():
        parser.error("run test-occam-runtime.py first; a real qualification.json is required")
    unittest.main(argv=[__file__], verbosity=2)
