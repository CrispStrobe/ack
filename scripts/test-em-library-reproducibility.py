#!/usr/bin/env python3
"""Compile, archive, link and execute repeatable C libraries for all EM models.

Each pair uses the same relative source names in separate working directories.
The first run selects TMPDIR with a distinct TMP; the second selects TMP by
leaving TMPDIR empty. Only the package builder's existing archive header
metadata normalization is permitted. Member and executable bytes stay intact.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    # Keep the first member larger: an odd second member must not inherit its
    # padding byte from the archiver's preceding buffered read.
    "first.c": "int first(int x) { if (x < 0) return 0; return x + x; }\n",
    "second.c": "int second(void) { return 44; }\n",
    "main.c": '#include <stdio.h>\nint first(int); int second(void);\n'
              'int main(void) { printf("ACK %d\\n", first(20) + second()); return 0; }\n',
}
MEMBERS = ("first.m", "second.m")
EXPECTED_STDOUT = b"ACK 84\n"
TIMEOUT = 30


def sha(data):
    return hashlib.sha256(data).hexdigest()


def executable(path):
    windows_path = path.with_name(path.name + ".exe")
    if not path.is_file() and windows_path.is_file():
        path = windows_path
    if not path.is_file():
        raise RuntimeError("required staged tool is missing: " + str(path))
    return path


def archive_checks(directory):
    """Check actual member bytes and padding using the input files' lengths."""
    data = (directory / "library.a").read_bytes()
    errors = []
    padding = []
    if data[:2] != (0o177454).to_bytes(2, "little"):
        errors.append("unexpected archive magic")
    offset = 2
    for name in MEMBERS:
        member = (directory / name).read_bytes()
        size = len(member)
        expected_size = (size >> 16).to_bytes(2, "little") + (size & 0xFFFF).to_bytes(2, "little")
        if data[offset:offset + 14] != name.encode().ljust(14, b"\0"):
            errors.append("wrong archive name/order: " + name)
        if data[offset + 22:offset + 26] != expected_size:
            errors.append("wrong archive member length: " + name)
        offset += 26
        if data[offset:offset + size] != member:
            errors.append("archive changed member bytes: " + name)
        offset += size
        if size % 2:
            byte = data[offset:offset + 1]
            padding.append({"member": name, "offset": offset, "hex": byte.hex()})
            if byte != b"\0":
                errors.append("nonzero or missing padding: " + name)
            offset += 1
    if offset != len(data):
        errors.append("unexpected archive length or trailing bytes")
    if not padding:
        errors.append("fixture no longer exercises odd member padding")
    return {"padding": padding, "errors": errors}


def compare(name, left, right):
    record = {"name": name, "left": str(left), "right": str(right), "equal": False}
    if not left.is_file() or not right.is_file():
        return record | {"error": "comparison artifact missing"}
    a, b = left.read_bytes(), right.read_bytes()
    record.update(equal=a == b, leftBytes=len(a), rightBytes=len(b),
                  leftSha256=sha(a), rightSha256=sha(b))
    if a != b:
        first = next(i for i in range(max(len(a), len(b))) if a[i:i + 1] != b[i:i + 1])
        record["firstDifference"] = {"offset": first, "leftHex": a[first:first + 16].hex(),
                                     "rightHex": b[first:first + 16].hex()}
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--output", type=Path,
                        default=ROOT / ".obj/em-library-reproducibility/pipeline")
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "summary.json"
    if receipt.exists():
        parser.error("--output already contains a receipt; choose a new directory to preserve it")
    report = {"schemaVersion": 1, "status": "running", "staging": str(staging),
              "testSha256": sha(Path(__file__).read_bytes()), "timeoutSeconds": TIMEOUT,
              "expectedStdoutHex": EXPECTED_STDOUT.hex(), "expectedExitCode": 0,
              "fixtures": {name: sha(text.encode()) for name, text in SOURCES.items()},
              "tools": {}, "runtimeFiles": {}, "cells": [], "commands": []}

    def save():
        receipt.write_text(json.dumps(report, indent=2) + "\n")

    def run(argv, directory, environment):
        command = {"argv": [str(arg) for arg in argv], "cwd": str(directory),
                   "environment": {key: environment[key] for key in ("ACKDIR", "TMP", "TMPDIR")}}
        report["commands"].append(command)
        started = time.monotonic()
        try:
            result = subprocess.run(command["argv"], cwd=directory, env=environment,
                                    capture_output=True, timeout=TIMEOUT)
            command.update(exitCode=result.returncode, stdoutHex=result.stdout.hex(),
                           stderrHex=result.stderr.hex())
        except subprocess.TimeoutExpired as error:
            command.update(exitCode=None, timedOut=True, stdoutHex=(error.stdout or b"").hex(),
                           stderrHex=(error.stderr or b"").hex())
            raise RuntimeError("command exceeded %d seconds" % TIMEOUT) from error
        except OSError as error:
            command.update(exitCode=None, error=str(error))
            raise
        finally:
            command["seconds"] = round(time.monotonic() - started, 6)
            save()
        if result.returncode:
            raise RuntimeError("command failed with exit %d: %s" % (result.returncode, argv[0]))
        return result

    try:
        tools = {name: executable(staging / path) for name, path in {
            "ack": "bin/ack", "aal": "bin/aal", "em_int": "lib/ack/em_int",
            "cpp": "lib/ack/cpp.ansi", "cem": "lib/ack/em_cemcom.ansi",
            "opt": "lib/ack/em_opt", "ass": "lib/ack/em_ass"}.items()}
        report["tools"] = {name: {"path": str(path), "sha256": sha(path.read_bytes())}
                           for name, path in tools.items()}
        normalizer = ROOT / "scripts/build-wasm.py"
        spec = importlib.util.spec_from_file_location("ack_build_wasm", normalizer)
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        report["archiveNormalizerSha256"] = sha(normalizer.read_bytes())
        for platform in ("em22", "em24", "em44"):
            for name in ("c-ansi.m", "libc.a", "libsys.a", "libend.a"):
                path = staging / "share/ack" / platform / name
                report["runtimeFiles"][str(path.relative_to(staging))] = sha(path.read_bytes())
            for optimization in (0, 1):
                cell = {"platform": platform, "optimization": optimization,
                        "status": "running", "runs": [], "comparisons": []}
                report["cells"].append(cell)
                pair = output / (platform + "-O" + str(optimization))
                directories = [pair / "first", pair / "second"]
                for number, directory in enumerate(directories):
                    row = {"directory": str(directory), "status": "running", "errors": [], "artifacts": {}}
                    cell["runs"].append(row)
                    try:
                        directory.mkdir(parents=True, exist_ok=False)
                        temporary = directory / ("tmp-distinct" if number == 0 else "tmp-fallback-longer")
                        primary = directory / "tmpdir-primary"
                        temporary.mkdir()
                        primary.mkdir()
                        environment = os.environ | {"ACKDIR": str(staging), "TMP": str(temporary),
                            "TMPDIR": str(primary) if number == 0 else ""}
                        for name, text in SOURCES.items():
                            (directory / name).write_bytes(text.encode())
                        (directory / "members.txt").write_bytes(b"first.m\nsecond.m\n")
                        flags = ["-m" + platform, "-O" + str(optimization)]
                        for name in MEMBERS:
                            run([tools["ack"], *flags, "-LIB", "-c", "-o", name,
                                 Path(name).with_suffix(".c").name], directory, environment)
                        run([tools["aal"], "qcF", "library.a", "members.txt"], directory, environment)
                        row["archive"] = archive_checks(directory)
                        row["errors"].extend(row["archive"]["errors"])
                        normalized = builder.canonical_archive((directory / "library.a").read_bytes())
                        (directory / "library.normalized.a").write_bytes(normalized)
                        run([tools["ack"], *flags, "-o", "program.out", "main.c", "library.a"],
                            directory, environment)
                        result = run([tools["em_int"], "program.out"], directory, environment)
                        row["execution"] = {"exitCode": result.returncode, "stdoutHex": result.stdout.hex(),
                                            "stderrHex": result.stderr.hex()}
                        if result.stdout != EXPECTED_STDOUT or result.stderr:
                            row["errors"].append("execution did not produce exactly ACK 84 followed by LF")
                    except (OSError, RuntimeError) as error:
                        row["errors"].append(str(error))
                    finally:
                        for name in (*SOURCES, *MEMBERS, "members.txt", "library.a",
                                     "library.normalized.a", "program.out", "int.mess"):
                            path = directory / name
                            if path.is_file():
                                data = path.read_bytes()
                                row["artifacts"][name] = {"bytes": len(data), "sha256": sha(data)}
                        row["status"] = "failed" if row["errors"] else "passed"
                        save()
                for name in (*MEMBERS, "library.normalized.a", "program.out"):
                    cell["comparisons"].append(compare(name, directories[0] / name, directories[1] / name))
                cell["status"] = "passed" if (all(row["status"] == "passed" for row in cell["runs"])
                    and all(item["equal"] for item in cell["comparisons"])) else "failed"
                print(platform, "O" + str(optimization), cell["status"], flush=True)
                save()
        report["status"] = "passed" if all(cell["status"] == "passed" for cell in report["cells"]) else "failed"
    except (OSError, RuntimeError, ImportError) as error:
        report.update(status="failed", error=str(error))
    finally:
        report["passedCells"] = sum(cell["status"] == "passed" for cell in report["cells"])
        report["failedCells"] = sum(cell["status"] != "passed" for cell in report["cells"])
        save()
    print("%s: %d/6 EM library pipeline cells" % (report["status"].upper(), report["passedCells"]))
    return report["status"] != "passed"


if __name__ == "__main__":
    raise SystemExit(main())
