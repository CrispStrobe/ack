#!/usr/bin/env python3
"""Independent acceptance/rejection controls for DOS86/DOS386 execution.

With no options, run the dependency-free result-protocol controls. Supply
--staging, --dosbox and a fresh --output directory to additionally execute
independently specified real-mode machine-code programs in actual DOSBox.
Only RUNNER.COM is compiled by ACK for DOS86. Add --cwsdpmi to exercise
protected-mode assembly guests and independently failing DPMI startup paths.
The guest controls do not use high-level ACK frontends to specify results.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import os
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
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


class HostCapture(unittest.TestCase):
    """A faulting guest can make DOSBox log without bound; capture stays bounded."""

    def test_flooding_host_streams_are_bounded_and_counted(self):
        size = 3 * gate.MAX_HOST_BYTES + 7
        program = ("import sys; sys.stdout.buffer.write(b'o' * 5); "
                   "sys.stderr.buffer.write(b'e' * %d)" % size)
        record = gate.run_process([sys.executable, "-c", program], ROOT, None, 30)
        self.assertEqual((record["exitCode"], record["timedOut"]), (0, False))
        self.assertTrue(record["captureComplete"], record)
        self.assertEqual(bytes.fromhex(record["stdoutHex"]), b"ooooo")
        self.assertEqual((record["stdoutBytes"], record["stdoutTruncated"]), (5, False))
        self.assertEqual(bytes.fromhex(record["stderrHex"]), b"e" * gate.MAX_HOST_BYTES)
        self.assertEqual((record["stderrBytes"], record["stderrTruncated"]), (size, True))

    def test_timeout_keeps_bounded_bytes(self):
        program = ("import sys, time; sys.stderr.buffer.write(b'x' * %d); sys.stderr.flush(); "
                   "time.sleep(30)" % (2 * gate.MAX_HOST_BYTES))
        record = gate.run_process([sys.executable, "-c", program], ROOT, None, 2)
        self.assertTrue(record["timedOut"])
        self.assertTrue(record["captureComplete"], record)
        self.assertEqual(record["stderrBytes"], 2 * gate.MAX_HOST_BYTES)
        self.assertEqual(len(bytes.fromhex(record["stderrHex"])), gate.MAX_HOST_BYTES)

    @unittest.skipUnless(os.name == "posix", "process-group cleanup is POSIX-specific")
    def test_exited_parent_does_not_end_capture_deadline(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            group = directory / "group"
            late = directory / "late-output"
            child = ("import pathlib,sys,time; time.sleep(2); "
                     "pathlib.Path(sys.argv[1]).write_text('late'); time.sleep(30)")
            parent = ("import os,pathlib,subprocess,sys; "
                      "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); "
                      "print('parent-exited',flush=True); "
                      "subprocess.Popen([sys.executable,'-c',sys.argv[2],sys.argv[3]])")
            try:
                started = time.monotonic()
                record = gate.run_process([sys.executable, "-c", parent, group, child, late],
                                          ROOT, None, 1)
                self.assertLess(time.monotonic() - started, 5, record)
                self.assertEqual(record["exitCode"], 0, record)
                self.assertTrue(record["timedOut"], record)
                self.assertTrue(record["captureComplete"], record)
                self.assertEqual(bytes.fromhex(record["stdoutHex"]), b"parent-exited\n")
                # Prove the descendant cannot mutate evidence after the return.
                time.sleep(1.2)
                self.assertFalse(late.exists(), record)
            finally:
                if group.exists():
                    try:
                        os.killpg(int(group.read_text()), signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def test_delayed_descendant_output_is_fully_captured(self):
        child = ("import sys,time; time.sleep(0.1); "
                 "sys.stdout.buffer.write(b'child-out\\n'); "
                 "sys.stderr.buffer.write(b'child-error\\n')")
        parent = ("import subprocess,sys; print('parent-out',flush=True); "
                  "subprocess.Popen([sys.executable,'-c',sys.argv[1]])")
        record = gate.run_process([sys.executable, "-c", parent, child], ROOT, None, 5)
        self.assertEqual((record["exitCode"], record["timedOut"]), (0, False), record)
        self.assertTrue(record["captureComplete"], record)
        self.assertNotIn("error", record)
        self.assertEqual(bytes.fromhex(record["stdoutHex"]), b"parent-out\nchild-out\n")
        self.assertEqual(bytes.fromhex(record["stderrHex"]), b"child-error\n")
        self.assertEqual(record["stdoutBytes"], 21)
        self.assertEqual(record["stderrBytes"], 12)

    @unittest.skipUnless(os.name == "posix", "escaped-session refusal is POSIX-specific")
    def test_unfinished_capture_is_an_explicit_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            child_pid = Path(temporary) / "child"
            child = "import time; time.sleep(30)"
            parent = ("import pathlib,subprocess,sys; "
                      "child=subprocess.Popen([sys.executable,'-c',sys.argv[2]],start_new_session=True); "
                      "pathlib.Path(sys.argv[1]).write_text(str(child.pid))")
            try:
                started = time.monotonic()
                record = gate.run_process([sys.executable, "-c", parent, child_pid, child],
                                          ROOT, None, 1)
                self.assertLess(time.monotonic() - started, 8, record)
                self.assertEqual(record["exitCode"], 0, record)
                self.assertTrue(record["timedOut"], record)
                self.assertFalse(record["captureComplete"], record)
                self.assertIn("capture did not reach EOF", record.get("error", ""))
                # Even perfect guest files cannot turn incomplete capture into a pass.
                files = {"STDOUT.TXT": b"OK\r\n", "STDERR.TXT": b"", "RESULT.BIN": b"\x00\x00"}
                self.assertEqual(gate.evaluate_dos_result(record, files, "OK\n")["status"], "failed")
            finally:
                # This control deliberately escapes the helper's POSIX group;
                # clean up only the exact child session created by this test.
                if child_pid.exists():
                    try:
                        os.killpg(int(child_pid.read_text()), signal.SIGKILL)
                    except ProcessLookupError:
                        pass


class ProtectedModeProtocol(unittest.TestCase):
    def files(self):
        return {"STDOUT.TXT": b"OK \r\n", "STDERR.TXT": b"", "RESULT.BIN": b"\x00\x00",
                "DPMIOK.TXT": b"READY\r\n", "DPMI.BIN": b"\x00\x00\x01\x00", "DPMIOUT.TXT": b""}

    def evaluate(self, files):
        return gate.evaluate_dos_result({"exitCode": 0, "timedOut": False}, files, "OK \n", target="msdos386")

    def test_installed_32bit_host_and_guest_success(self):
        self.assertEqual(self.evaluate(self.files())["status"], "passed")

    def test_each_startup_record_is_required_even_with_successful_guest(self):
        for missing in ("DPMIOK.TXT", "DPMI.BIN", "DPMIOUT.TXT"):
            files = self.files()
            del files[missing]
            with self.subTest(missing=missing):
                self.assertEqual(self.evaluate(files)["status"], "failed")

    def test_nonzero_query_result_is_not_an_installed_host(self):
        for probe in (b"\x87\x16\x01\x00", b"\x01\x00\x01\x00", b"\x00\x01\x01\x00"):
            files = dict(self.files(), **{"DPMI.BIN": probe})
            with self.subTest(probe=probe.hex()):
                self.assertEqual(self.evaluate(files)["status"], "failed")

    def test_16bit_only_dpmi_host_is_rejected(self):
        for flags in (0, 2, 0x100, 0xfffe):
            files = dict(self.files(), **{"DPMI.BIN": b"\x00\x00" + struct.pack("<H", flags)})
            with self.subTest(flags=flags):
                self.assertEqual(self.evaluate(files)["status"], "failed")

    def test_other_capability_bits_do_not_hide_32bit_support(self):
        for flags in (1, 3, 0x101):
            files = dict(self.files(), **{"DPMI.BIN": b"\x00\x00" + struct.pack("<H", flags)})
            with self.subTest(flags=flags):
                self.assertEqual(self.evaluate(files)["status"], "passed")

    def test_probe_must_be_exactly_two_words(self):
        for probe in (b"", b"\x00\x00", b"\x00\x00\x01", b"\x00\x00\x01\x00\x00"):
            files = dict(self.files(), **{"DPMI.BIN": probe})
            with self.subTest(probe=probe.hex()):
                self.assertEqual(self.evaluate(files)["status"], "failed")

    def test_startup_marker_is_exact(self):
        for marker in (b"", b"READY", b"READY\n", b"READY \r\n", b"READY\r\nREADY\r\n"):
            files = dict(self.files(), **{"DPMIOK.TXT": marker})
            with self.subTest(marker=marker):
                self.assertEqual(self.evaluate(files)["status"], "failed")

    def test_failure_marker_overrides_all_success_evidence(self):
        for failure in (b"", b"FAILED\r\n"):
            files = dict(self.files(), **{"DPMIFAIL.TXT": failure})
            self.assertEqual(self.evaluate(files)["status"], "failed")

    def test_duplicate_startup_names_are_rejected(self):
        for name in ("DPMIOK.TXT", "DPMI.BIN", "DPMIOUT.TXT"):
            files = self.files()
            files[name.lower()] = files[name]
            with self.subTest(name=name):
                self.assertEqual(self.evaluate(files)["status"], "failed")

    def test_good_startup_does_not_override_guest_exit(self):
        files = dict(self.files(), **{"RESULT.BIN": b"\x01\x00"})
        self.assertEqual(self.evaluate(files)["status"], "failed")

    def test_cwsdpmi_is_required_before_any_external_invocation(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(RuntimeError, "requires a CWSDPMI"):
                gate.prepare_dos_runner("absent-ack", "absent-emulator", "dosbox-x",
                                        Path(temporary) / "preparation", 1, target="msdos386")

    def test_changed_cwsdpmi_is_rejected_at_final_verification(self):
        with tempfile.TemporaryDirectory() as temporary:
            binary = Path(temporary) / "CWSDPMI.EXE"
            binary.write_bytes(b"original DPMI binary")
            runner = {"immutableFiles": {"cwsdpmi": {"path": str(binary.resolve()),
                      "sha256": sha(binary), "bytes": binary.stat().st_size}},
                      "libraryPath": os.environ.get("LD_LIBRARY_PATH", "")}
            gate.verify_dos_runner(runner)
            binary.write_bytes(b"modified DPMI binary")
            with self.assertRaisesRegex(RuntimeError, "input changed: cwsdpmi"):
                gate.verify_dos_runner(runner)

    def test_wrong_cwsdpmi_in_provisioning_receipt_is_rejected_before_launch(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            binary = directory / "CWSDPMI.EXE"
            binary.write_bytes(b"local DPMI dependency")
            receipt = directory / "provisioning.json"
            receipt.write_text(json.dumps({"manifestSha256": sha(gate.DEPENDENCIES),
                               "dosboxSha256": sha(Path(sys.executable).resolve()),
                               "cwsdpmiSha256": "0" * 64}))
            with self.assertRaisesRegex(RuntimeError, "different CWSDPMI executable"):
                gate.prepare_dos_runner(sys.executable, sys.executable, "dosbox-x",
                    directory / "preparation", 1, receipt, target="msdos386", cwsdpmi=binary)
            report = json.loads((directory / "preparation/preparation.json").read_text())
            self.assertNotIn("version", report)
            self.assertNotIn("compileLauncher", report)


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


def dpmi_substitute(exit_code):
    """Independent MZ executable: MOV AX,4Cxxh; INT 21h; no resident host.

    This test-only substitute proves the installer-error and zero-exit/no-host
    cases. The 32-byte MZ header has no relocations and a real allocated stack.
    """
    program = b"\xb8" + struct.pack("<H", 0x4c00 | exit_code) + b"\xcd\x21"
    header = struct.pack("<14H", 0x5a4d, 32 + len(program), 1, 0, 2,
                         0x100, 0xffff, 0, 0x1000, 0, 0, 0, 0x1c, 0)
    return header + b"\x00" * 4 + program


def protected_mode_controls(args, output):
    """Real i386 guests plus independent MZ DPMI-startup substitutions."""
    output.mkdir(parents=True, exist_ok=False)
    inputs = output / "inputs"
    inputs.mkdir()
    source = ROOT / "tests/wasm/dos386-control.s"
    report = {"schemaVersion": 1, "status": "running",
              "scope": "Native ACK assembled i386 protected-mode guests; literal output/exit oracles; independent fake DPMI startup MZ programs",
              "sourceRevision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "sourceSha256": {str(path.relative_to(ROOT)): sha(path) for path in
                               (source, ROOT / "tests/wasm/dos-dpmi-probe.s", ADAPTER, Path(__file__).resolve())},
              "cells": []}
    failed = False
    try:
        native_ack = args.staging.resolve() / "bin/ack"
        runner = gate.prepare_dos_runner(native_ack, args.dosbox, args.flavor,
            output / "preparation", args.timeout, args.dependency_receipt,
            target="msdos386", cwsdpmi=args.cwsdpmi)
        report["runner"] = runner
        env = dict(os.environ, ACKDIR=str(args.staging.resolve()))
        variants = [
            ("success", None, "OK \n", True, "0000", b"OK \r\n", b""),
            ("guest-exit-one", "GUEST_EXIT_ONE", "OK \n", False, "0100", b"OK \r\n", b""),
            ("wrong-output", "GUEST_WRONG_OUTPUT", "OK \n", False, "0000", b"WRONG\r\n", b""),
            ("missing-space", "GUEST_MISSING_SPACE", "OK \n", False, "0000", b"OK\r\n", b""),
            ("guest-stderr", "GUEST_STDERR", "", False, "0000", b"", b"ERR\r\n"),
            ("guest-timeout", "GUEST_TIMEOUT", "", False, None, b"LOOP\r\n", b""),
        ]
        success_directory = None
        for name, define, expected, accepted, status, stdout, stderr in variants:
            artifact = inputs / (name + ".exe")
            command = [native_ack, "-mmsdos386", "-.c", "-o", artifact]
            if define:
                command.append("-D" + define + "=1")
            command.append(source)
            compiled = gate.run_process(command, inputs, env, args.timeout)
            row = {"case": name, "compile": compiled, "passed": False}
            report["cells"].append(row)
            if (compiled["exitCode"] != 0 or compiled["timedOut"] or compiled.get("error")
                    or not artifact.is_file()):
                failed = True
                print("DOS386", name, "COMPILE FAILED", flush=True)
                continue
            original = artifact.read_bytes()
            directory = output / name
            timeout = min(args.timeout, 5.0) if name == "guest-timeout" else args.timeout
            result = gate.execute_dos_artifact(artifact, expected, runner, directory, timeout)
            checks = {"classification": result.get("status") == ("passed" if accepted else "failed"),
                      "inputUnchanged": artifact.read_bytes() == original,
                      "realDpmiStartup": result.get("dpmiStartup", {}).get("markerHex") == b"READY\r\n".hex()}
            if name == "guest-timeout":
                checks.update(actualTimeout=result.get("timedOut") is True,
                              guestReachedLoop=result.get("stdoutHex") == stdout.hex(),
                              noCompletedGuestStatus=result.get("dosResultHex") is None,
                              actualStderr=result.get("stderrHex") == stderr.hex())
            else:
                checks.update(hostSuccess=result.get("exitCode") == 0 and result.get("timedOut") is False,
                              actualGuestStatus=result.get("dosResultHex") == status,
                              actualStdout=result.get("stdoutHex") == stdout.hex(),
                              actualStderr=result.get("stderrHex") == stderr.hex())
            if not accepted:
                checks["rejectionReason"] = bool(result.get("errors"))
            if accepted and result.get("status") == "passed":
                gate.verify_dos_execution(result, directory)
                success_directory = directory
            row.update(inputSha256=sha(artifact), inputBytes=len(original), expectedOutput=expected,
                       expectedAcceptance=accepted, checks=checks, execution=result, passed=all(checks.values()))
            failed = failed or not row["passed"]
            print("DOS386", name, "passed" if row["passed"] else "FAILED", flush=True)

        guest = inputs / "success.exe"
        for name, exit_code in (("dpmi-startup-exit-one", 1), ("dpmi-startup-no-host", 0)):
            substitute = inputs / (name + ".exe")
            substitute.write_bytes(dpmi_substitute(exit_code))
            # Deliberate substitutions have their own recorded identity and no
            # claimed provisioner receipt. The positive runner above retains the
            # supplied pinned receipt; no production identity check is disabled.
            rejected_runner = gate.prepare_dos_runner(native_ack, args.dosbox, args.flavor,
                output / (name + "-preparation"), args.timeout,
                target="msdos386", cwsdpmi=substitute)
            directory = output / name
            result = gate.execute_dos_artifact(guest, "OK \n", rejected_runner, directory, args.timeout)
            files = {path.name.upper(): path.read_bytes() for path in directory.iterdir() if path.is_file()}
            checks = {"classification": result.get("status") == "failed",
                      "hostSuccess": result.get("exitCode") == 0 and result.get("timedOut") is False,
                      "failureMarker": files.get("DPMIFAIL.TXT") == b"FAILED\r\n",
                      "noSuccessMarker": "DPMIOK.TXT" not in files,
                      "noGuestResult": "RESULT.BIN" not in files,
                      "guestNotLaunched": "STDOUT.TXT" not in files and "STDERR.TXT" not in files,
                      "rejectionReason": bool(result.get("errors"))}
            if exit_code:
                checks["probeNotRun"] = "DPMI.BIN" not in files
            else:
                probe = files.get("DPMI.BIN", b"")
                checks["actualProbeRejectedMissingHost"] = len(probe) == 4 and probe[:2] != b"\x00\x00"
            row = {"case": name, "substituteHex": substitute.read_bytes().hex(),
                   "runner": rejected_runner, "execution": result, "checks": checks,
                   "passed": all(checks.values())}
            report["cells"].append(row)
            failed = failed or not row["passed"]
            print("DOS386", name, "passed" if row["passed"] else "FAILED", flush=True)

        if success_directory is not None:
            before = file_inventory(success_directory)
            result = gate.execute_dos_artifact(inputs / "guest-timeout.exe", "OK \n",
                                               runner, success_directory, 2.0)
            checks = {"classification": result.get("status") == "failed",
                      "rejectionReason": bool(result.get("errors")),
                      "notLaunched": "command" not in result,
                      "existingEvidencePreserved": file_inventory(success_directory) == before}
            row = {"case": "stale-success-directory", "execution": result,
                   "checks": checks, "passed": all(checks.values())}
        else:
            row = {"case": "stale-success-directory", "passed": False,
                   "error": "real protected-mode success prerequisite failed"}
        report["cells"].append(row)
        failed = failed or not row["passed"]
        print("DOS386", row["case"], "passed" if row["passed"] else "FAILED", flush=True)
        gate.verify_dos_runner(runner)
    except BaseException as error:
        failed = True
        report["error"] = f"{type(error).__name__}: {error}"
        print("DOS386 " + report["error"], file=sys.stderr, flush=True)
        if not isinstance(error, Exception):
            raise
    finally:
        unchanged = all(sha(ROOT / name) == digest for name, digest in report["sourceSha256"].items())
        report["sourceUnchanged"] = unchanged
        failed = failed or not unchanged
        report["retainedFiles"] = file_inventory(output)
        report["status"] = "failed" if failed else "passed"
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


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
        if args.cwsdpmi is not None:
            protected = protected_mode_controls(args, output / "dos386")
            report["dos386"] = {"receipt": "dos386/qualification.json", "status": protected["status"],
                                "cells": len(protected["cells"]),
                                "passed": sum(row["passed"] for row in protected["cells"])}
            failed = failed or protected["status"] != "passed"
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
    parser.add_argument("--cwsdpmi", type=Path, help="also require protected-mode DOS386 and DPMI-startup controls")
    parser.add_argument("--timeout", type=float, default=25.0)
    args = parser.parse_args()
    if bool(args.staging) != bool(args.output):
        parser.error("--staging and --output must be supplied together")
    if args.dependency_receipt is not None and args.staging is None:
        parser.error("--dependency-receipt requires real DOS controls with --staging and --output")
    if args.cwsdpmi is not None and args.staging is None:
        parser.error("--cwsdpmi requires real DOS controls with --staging and --output")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a positive finite number")
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls)
                               for cls in (ResultProtocol, HostCapture, ProtectedModeProtocol))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 1
    return actual_controls(args, result) if args.staging else 0


if __name__ == "__main__":
    raise SystemExit(main())
