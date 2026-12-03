#!/usr/bin/env python3
"""Independent acceptance/rejection controls for DOS86 matrix execution.

With no options, run the dependency-free result-protocol controls. Supply
--staging, --dosbox and a fresh --output directory to additionally execute
independently specified real-mode machine-code programs in actual DOSBox.
Only RUNNER.COM is compiled by ACK; the guest controls do not depend on ACK
frontends agreeing with themselves about program output or termination.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "scripts/dos_execution.py"
SPEC = importlib.util.spec_from_file_location("dos_execution", ADAPTER)
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ResultProtocol(unittest.TestCase):
    """The expectations here are literal protocol values, not adapter output."""

    def evaluate(self, *, files=None, expected="OK \n", exit_code=0,
                 timed_out=False, process_error=None):
        if files is None:
            files = {"STDOUT.TXT": b"OK \r\n", "STDERR.TXT": b"",
                     "RESULT.BIN": b"\x00\x00"}
        process = {"exitCode": exit_code, "timedOut": timed_out,
                   "stdoutHex": b"DOSBox host banner\n".hex(), "stderrHex": ""}
        if process_error is not None:
            process["error"] = process_error
        return gate.evaluate_dos86_result(process, files, expected)

    def accepted(self, **kwargs):
        result = self.evaluate(**kwargs)
        self.assertEqual(result["status"], "passed", result)
        return result

    def rejected(self, **kwargs):
        result = self.evaluate(**kwargs)
        self.assertEqual(result["status"], "failed", result)
        self.assertTrue(result["errors"], result)
        return result

    def test_exact_status_and_output(self):
        result = self.accepted()
        self.assertEqual(result["dosResultHex"], "0000")
        self.assertEqual(result["stdoutHex"], b"OK \r\n".hex())
        self.assertEqual(result["stderrHex"], "")

    def test_lf_output_is_accepted(self):
        self.accepted(files={"STDOUT.TXT": b"OK \n", "STDERR.TXT": b"",
                             "RESULT.BIN": b"\x00\x00"})

    def test_empty_output_is_accepted_when_expected(self):
        self.accepted(files={"STDOUT.TXT": b"", "STDERR.TXT": b"",
                             "RESULT.BIN": b"\x00\x00"}, expected="")

    def test_lowercase_dos_filenames_are_accepted(self):
        self.accepted(files={"stdout.txt": b"OK \r\n", "stderr.txt": b"",
                             "result.bin": b"\x00\x00"})

    def test_guest_exit_one_rejected_despite_host_success(self):
        self.rejected(files={"STDOUT.TXT": b"OK \r\n", "STDERR.TXT": b"",
                             "RESULT.BIN": b"\x01\x00"})

    def test_guest_termination_type_is_checked(self):
        for status in (b"\x00\x01", b"\x00\x02", b"\x00\x03", b"\x00\xff"):
            with self.subTest(status=status.hex()):
                self.rejected(files={"STDOUT.TXT": b"OK \r\n", "STDERR.TXT": b"",
                                     "RESULT.BIN": status})

    def test_result_must_be_exactly_two_bytes(self):
        for status in (b"", b"\x00", b"\x00\x00\x00", b"\x00\x00\x00\x00"):
            with self.subTest(status=status.hex()):
                self.rejected(files={"STDOUT.TXT": b"OK \r\n", "STDERR.TXT": b"",
                                     "RESULT.BIN": status})

    def test_each_result_file_is_required(self):
        for missing in ("STDOUT.TXT", "STDERR.TXT", "RESULT.BIN"):
            files = {"STDOUT.TXT": b"OK \r\n", "STDERR.TXT": b"",
                     "RESULT.BIN": b"\x00\x00"}
            del files[missing]
            with self.subTest(missing=missing):
                self.rejected(files=files)

    def test_duplicate_case_aliases_are_rejected(self):
        for duplicate in ("STDOUT.TXT", "STDERR.TXT", "RESULT.BIN"):
            files = {"STDOUT.TXT": b"OK \r\n", "STDERR.TXT": b"",
                     "RESULT.BIN": b"\x00\x00"}
            files[duplicate.lower()] = files[duplicate]
            with self.subTest(duplicate=duplicate):
                self.rejected(files=files)

    def test_guest_stderr_must_be_empty(self):
        for errors in (b"diagnostic\r\n", b" ", b"\x00"):
            with self.subTest(stderr=errors.hex()):
                self.rejected(files={"STDOUT.TXT": b"OK \r\n", "STDERR.TXT": errors,
                                     "RESULT.BIN": b"\x00\x00"})

    def test_whitespace_is_not_trimmed(self):
        for output in (b"OK\r\n", b" OK \r\n", b"OK  \r\n", b"OK \r\n\r\n",
                       b"OK \t\r\n", b"OK "):
            with self.subTest(stdout=output.hex()):
                self.rejected(files={"STDOUT.TXT": output, "STDERR.TXT": b"",
                                     "RESULT.BIN": b"\x00\x00"})

    def test_lone_carriage_return_is_not_normalized(self):
        self.rejected(files={"STDOUT.TXT": b"OK \r", "STDERR.TXT": b"",
                             "RESULT.BIN": b"\x00\x00"})

    def test_wrong_output_is_rejected_with_zero_guest_exit(self):
        self.rejected(files={"STDOUT.TXT": b"runtime failure\r\n", "STDERR.TXT": b"",
                             "RESULT.BIN": b"\x00\x00"})

    def test_embedded_nul_is_not_discarded(self):
        self.rejected(files={"STDOUT.TXT": b"OK \x00\r\n", "STDERR.TXT": b"",
                             "RESULT.BIN": b"\x00\x00"})

    def test_host_failure_overrides_successful_guest_files(self):
        for exit_code in (1, -9, None):
            with self.subTest(exit_code=exit_code):
                self.rejected(exit_code=exit_code)

    def test_timeout_overrides_successful_guest_files(self):
        self.rejected(timed_out=True)

    def test_process_error_overrides_successful_guest_files(self):
        self.rejected(process_error="emulator invocation failed")

    def test_dos_eof_byte_is_not_silently_removed(self):
        self.rejected(files={"STDOUT.TXT": b"OK \r\n\x1a", "STDERR.TXT": b"",
                             "RESULT.BIN": b"\x00\x00"})

    def test_existing_success_evidence_cannot_be_reused(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "RESULT.BIN").write_bytes(b"\x00\x00")
            (directory / "STDOUT.TXT").write_bytes(b"OK \r\n")
            (directory / "STDERR.TXT").write_bytes(b"")
            before = file_inventory(directory)
            # There is deliberately no emulator or launcher here: freshness
            # must fail before invoking or depending on any external tool.
            result = gate.execute_dos86_artifact(
                directory / "absent.com", "OK \n",
                {"kind": "native-dos86", "status": "available"}, directory, 1)
            self.assertEqual(result["status"], "failed", result)
            self.assertTrue(any("stale" in error for error in result["errors"]), result)
            self.assertNotIn("command", result)
            self.assertEqual(file_inventory(directory), before)


def write_program(data, *, handle=1, exit_code=0):
    """8086 COM: write exact bytes with INT 21h/40h, then INT 21h/4Ch.

    The 18-byte instruction sequence is independent of ACK and RUNNER.COM.
    DOS loads COM files at CS:0100h with DS=CS, so data begins at 0112h.
    MOV BX,handle; MOV DX,0112h; MOV CX,length; MOV AH,40h; INT 21h;
    MOV AX,4C00h|exit_code; INT 21h; followed by the literal payload.
    """
    code = (b"\xbb" + struct.pack("<H", handle) + b"\xba\x12\x01\xb9"
            + struct.pack("<H", len(data)) + b"\xb4\x40\xcd\x21\xb8"
            + struct.pack("<H", 0x4C00 | exit_code) + b"\xcd\x21")
    if len(code) != 18:
        raise RuntimeError("incorrect independently specified COM code length")
    return code + data


def file_inventory(directory):
    return {str(path.relative_to(directory)): {"bytes": path.stat().st_size, "sha256": sha(path)}
            for path in sorted(directory.rglob("*")) if path.is_file()}


# Write and explicitly close stdout, then loop forever. Closing the DOS handle
# makes the marker durable before the emulator is killed. Seeing it proves the
# guest ran, distinguishing a guest timeout from a stalled emulator startup.
# MOV BX,1; MOV DX,0113h; MOV CX,6; MOV AH,40h; INT 21h;
# MOV AH,3Eh; INT 21h; JMP short -2; followed by the six marker bytes.
LOOP_PROGRAM = bytes.fromhex("bb0100ba1301b90600b440cd21b43ecd21ebfe") + b"LOOP\r\n"


def actual_controls(args, unit_result):
    output = args.output.resolve()
    if output.exists():
        raise RuntimeError("use a fresh output directory for real DOS controls")
    output.mkdir(parents=True)
    source_paths = [Path(__file__).resolve(), ADAPTER, ROOT / "tests/occam/dos-runner.s"]
    sources = {str(path.relative_to(ROOT)): sha(path) for path in source_paths}
    report = {
        "schemaVersion": 1, "status": "running",
        "scope": "Independent DOS86 result controls in native DOSBox; hand-encoded 8086 guests; ACK builds only the existing launcher",
        "sourceRevision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "sourceStatus": subprocess.check_output(["git", "status", "--porcelain", "--", *sources], cwd=ROOT, text=True),
        "sourceSha256": sources,
        "unitControls": {"groups": unit_result.testsRun, "passed": unit_result.wasSuccessful()},
        "cells": [],
    }
    failed = False
    try:
        dosbox = Path(shutil.which(args.dosbox) or args.dosbox).resolve()
        runner = gate.prepare_dos86_runner(
            args.staging.resolve() / "bin/ack", dosbox, args.flavor,
            output / "preparation", args.timeout, args.dependency_receipt)
        report["runner"] = runner
        inputs = output / "inputs"
        inputs.mkdir()
        # Every expected byte and termination condition is specified here,
        # independently of the adapter's own classification.
        fixtures = [
            ("success", write_program(b"OK \r\n"), "OK \n", True, "0000", b"OK \r\n", b""),
            ("guest-exit-one", write_program(b"OK \r\n", exit_code=1), "OK \n", False, "0100", b"OK \r\n", b""),
            ("wrong-output", write_program(b"WRONG\r\n"), "OK \n", False, "0000", b"WRONG\r\n", b""),
            ("missing-space", write_program(b"OK\r\n"), "OK \n", False, "0000", b"OK\r\n", b""),
            ("guest-stderr", write_program(b"ERR\r\n", handle=2), "", False, "0000", b"", b"ERR\r\n"),
            ("guest-timeout", LOOP_PROGRAM, "", False, None, b"LOOP\r\n", b""),
        ]
        success_directory = None
        for name, program, expected, accepted, status, stdout, stderr in fixtures:
            image = inputs / (name + ".com")
            image.write_bytes(program)
            directory = output / name
            timeout = min(args.timeout, 5.0) if name == "guest-timeout" else args.timeout
            result = gate.execute_dos86_artifact(image, expected, runner, directory, timeout)
            checks = {
                "classification": result.get("status") == ("passed" if accepted else "failed"),
                "inputUnchanged": image.read_bytes() == program,
            }
            if name == "guest-timeout":
                checks.update({
                    "actualTimeout": result.get("timedOut") is True,
                    "guestReachedLoop": result.get("stdoutHex") == stdout.hex(),
                    "noCompletedGuestStatus": result.get("dosResultHex") is None,
                    "actualStderr": result.get("stderrHex") == stderr.hex(),
                })
            else:
                checks.update({
                    "hostSuccess": result.get("exitCode") == 0 and result.get("timedOut") is False,
                    "actualGuestStatus": result.get("dosResultHex") == status,
                    "actualStdout": result.get("stdoutHex") == stdout.hex(),
                    "actualStderr": result.get("stderrHex") == stderr.hex(),
                })
            if not accepted:
                checks["rejectionReason"] = bool(result.get("errors"))
            row = {"case": name, "inputHex": program.hex(), "inputSha256": sha(image),
                   "expectedOutput": expected, "expectedAcceptance": accepted,
                   "checks": checks, "execution": result, "passed": all(checks.values())}
            report["cells"].append(row)
            failed = failed or not row["passed"]
            print(name, "passed" if row["passed"] else "FAILED", flush=True)
            if name == "success" and row["passed"]:
                success_directory = directory

        # A previous real success must never qualify a later failed/infinite
        # program. Supply its already-populated directory, retaining every byte.
        if success_directory is not None:
            before = file_inventory(success_directory)
            result = gate.execute_dos86_artifact(inputs / "guest-timeout.com", "OK \n",
                                                runner, success_directory, 2.0)
            checks = {"classification": result.get("status") == "failed",
                      "rejectionReason": bool(result.get("errors")),
                      "existingEvidencePreserved": file_inventory(success_directory) == before}
            row = {"case": "stale-success-directory", "checks": checks,
                   "execution": result, "passed": all(checks.values())}
            report["cells"].append(row)
            failed = failed or not row["passed"]
            print(row["case"], "passed" if row["passed"] else "FAILED", flush=True)
        else:
            failed = True
            report["cells"].append({"case": "stale-success-directory", "passed": False,
                                    "error": "real success prerequisite failed"})
    except BaseException as error:
        failed = True
        report["error"] = f"{type(error).__name__}: {error}"
        print(report["error"], file=sys.stderr, flush=True)
        if not isinstance(error, Exception):
            raise
    finally:
        unchanged = sources == {str(path.relative_to(ROOT)): sha(path) for path in source_paths}
        report["sourceUnchanged"] = unchanged
        failed = failed or not unchanged
        report["retainedFiles"] = file_inventory(output)
        report["status"] = "failed" if failed else "passed"
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path)
    parser.add_argument("--dosbox", default="dosbox-x")
    parser.add_argument("--flavor", choices=("dosbox", "dosbox-x"), default="dosbox-x")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--dependency-receipt", type=Path)
    parser.add_argument("--timeout", type=float, default=25.0)
    args = parser.parse_args()
    if bool(args.staging) != bool(args.output):
        parser.error("--staging and --output must be supplied together")
    if args.dependency_receipt is not None and args.staging is None:
        parser.error("--dependency-receipt requires real DOS controls with --staging and --output")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a positive finite number")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ResultProtocol)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 1
    return actual_controls(args, result) if args.staging else 0


if __name__ == "__main__":
    raise SystemExit(main())
