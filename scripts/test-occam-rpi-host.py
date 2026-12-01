#!/usr/bin/env python3
"""Check real RPI Occam UART byte traces and unavailable-clock rejection.

This is a host protocol check with controlled UART readiness and bytes, not
VideoCore CPU or physical hardware execution. ACK's actual FILE layout and
getc macro are used so buffered bytes are tested before hardware polling.
The clock check uses the real NOW and target time sources with host libc abort.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shlex
import shutil
import signal
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline-read", type=Path,
                        help="optional preserved pre-repair RPI read.c for a controlled failing comparison")
    parser.add_argument("--baseline-now", type=Path,
                        help="optional preserved pre-repair Occam now.c for a controlled unavailable-clock comparison")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    include = output / "include/ack"
    include.mkdir(parents=True, exist_ok=True)
    file_header = ROOT / "lang/cem/libcc.ansi/headers/ack/emufile.h"
    shutil.copyfile(file_header, include / "emufile.h")
    sources = [ROOT / p for p in ("tests/occam/rpi-host/channels.c",
        "lang/occam/lib/adapters/rpi.c", "plat/rpi/libsys/read.c",
        "plat/rpi/libsys/write.c", "plat/rpi/libsys/tcgetattr.c", "plat/rpi/libsys/tcsetattr.c")]
    inputs = sources + [ROOT / p for p in ("tests/occam/rpi-host/stdio.h",
        "plat/rpi/libsys/libsys.h", "plat/rpi/include/termios.h",
        "h/ocm_chan.h", "h/ocm_parco.h", "lang/occam/lib/unixio.h",
        "tests/occam/rpi-host/clock.c", "lang/occam/lib/now.c",
        "plat/rpi/libsys/time.c")]
    inputs += [file_header, Path(__file__).resolve()]
    compiler = shlex.split(os.environ.get("CC", "cc"))
    # This protocol harness must call the linked target read/write routines.
    # Host FORTIFY can redirect read to glibc's __read_chk and bypass them.
    # The independent clock check below keeps normal host hardening.
    options = ["-std=c99", "-O2", "-Wall", "-Wextra", "-fsanitize=undefined",
               "-fno-sanitize-recover=all", "-U_FORTIFY_SOURCE", "-Dabort=ocm_test_abort"]
    for path in (ROOT / "tests/occam/rpi-host", include.parent,
                 ROOT / "plat/rpi/include", ROOT / "plat/rpi/libsys",
                 ROOT / "lang/occam/lib", ROOT / "h"):
        options.append("-I" + str(path))
    report = {"schemaVersion": 1, "status": "running",
              "scope": "Host UART byte traces and unavailable-clock rejection; no VideoCore CPU or hardware execution",
              "sourceRevision": subprocess.check_output(
                  ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "sourceDirty": subprocess.check_output(
                  ["git", "status", "--porcelain"], cwd=ROOT, text=True).splitlines(),
              "sourceSha256": {str(p.relative_to(ROOT)): sha(p) for p in inputs},
              "compiler": subprocess.check_output(compiler + ["--version"], text=True).splitlines()[0],
              "cases": []}

    def run(name, read_source, wrong, expected_code):
        binary = output / name
        binary.unlink(missing_ok=True)
        selected = [read_source if p.name == "read.c" else p for p in sources]
        command = compiler + options + ["-DWRONG_EXPECTATION=" + str(wrong),
                                      *map(str, selected), "-o", str(binary)]
        compiled = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=60)
        (output / (name + ".compile.log")).write_bytes(compiled.stdout + compiled.stderr)
        row = {"name": name, "command": command, "readSourceSha256": sha(read_source),
               "compileExit": compiled.returncode, "expectedExit": expected_code}
        report["cases"].append(row)
        if compiled.returncode:
            raise RuntimeError("host compilation failed: " + name)
        actual = subprocess.run([str(binary)], cwd=output, capture_output=True, timeout=30)
        row.update(exitCode=actual.returncode, stdoutHex=actual.stdout.hex(),
                   stderrHex=actual.stderr.hex(), binarySha256=sha(binary))
        if expected_code == 0:
            match = re.fullmatch(rb"(\d+) RPI channel and UART checks passed\n", actual.stdout)
            row["checks"] = int(match[1]) if match else 0
            valid_output = match is not None and row["checks"] >= 80
        else:
            valid_output = actual.stdout == b"FAIL independent UART input-byte oracle\n"
        row["passed"] = actual.returncode == expected_code and not actual.stderr and valid_output
        if not row["passed"]:
            raise RuntimeError("host protocol mismatch: " + name + ": " + str(row))
        print("PASS", name, row.get("checks", "expected failure"))

    def run_clock(name, now_source, expected_code, expected_stderr):
        # Use the actual target zero-clock source for the pre-repair comparison.
        # Host libc supplies abort; no UART/stdio shim or abort replacement is
        # involved in this check. A returned NOW always fails the fixture.
        binary = output / name
        binary.unlink(missing_ok=True)
        command = compiler + ["-std=c99", "-O2", "-Wall", "-Wextra",
                              "-fsanitize=undefined", "-fno-sanitize-recover=all",
                              "-D__rpi", str(ROOT / "tests/occam/rpi-host/clock.c"),
                              str(now_source), str(ROOT / "plat/rpi/libsys/time.c"),
                              "-o", str(binary)]
        compiled = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=60)
        (output / (name + ".compile.log")).write_bytes(compiled.stdout + compiled.stderr)
        row = {"name": name, "command": command, "nowSourceSha256": sha(now_source),
               "compileExit": compiled.returncode, "expectedExit": expected_code,
               "expectedStderrHex": expected_stderr.hex()}
        report["cases"].append(row)
        if compiled.returncode:
            raise RuntimeError("host clock compilation failed: " + name)

        def disable_core_dumps():
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        actual = subprocess.run([str(binary)], cwd=output, capture_output=True,
                                timeout=30, preexec_fn=disable_core_dumps)
        row.update(exitCode=actual.returncode, stdoutHex=actual.stdout.hex(),
                   stderrHex=actual.stderr.hex(), binarySha256=sha(binary))
        row["passed"] = (actual.returncode == expected_code and not actual.stdout
                         and actual.stderr == expected_stderr)
        if not row["passed"]:
            raise RuntimeError("host clock mismatch: " + name + ": " + str(row))
        print("PASS", name, "expected exit", expected_code)

    try:
        if args.baseline_read:
            baseline = args.baseline_read.resolve()
            report["baselineReadSource"] = str(baseline)
            run("baseline", baseline, 0, 90)
        run("repaired", ROOT / "plat/rpi/libsys/read.c", 0, 0)
        run("wrong-oracle", ROOT / "plat/rpi/libsys/read.c", 1, 90)
        if args.baseline_now:
            baseline = args.baseline_now.resolve()
            report["baselineNowSource"] = str(baseline)
            run_clock("baseline-clock", baseline, 91, b"unexpected NOW return: 0\n")
        run_clock("unavailable-clock", ROOT / "lang/occam/lib/now.c",
                  -signal.SIGABRT, b"Occam NOW is unavailable on rpi\n")
        report["sourcesUnchanged"] = all(
            sha(ROOT / path) == digest for path, digest in report["sourceSha256"].items())
        if not report["sourcesUnchanged"]:
            raise RuntimeError("source inputs changed during qualification")
        report["status"] = "passed"
    except BaseException:
        report["status"] = "failed"
        raise
    finally:
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
