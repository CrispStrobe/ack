#!/usr/bin/env python3
"""Check logical C source metadata without changing code or debug records.

Each logical input is compiled under two physical .i filenames. An optional
unfixed compiler retains the original wrong-name failures and must emit the
same compact bytes before the final ms_src message. This is a frontend gate,
not whole-package or debug-build reproducibility qualification.
"""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from brickwright_provenance import BUILD_PRODUCTS, sha256, source_metadata


ROOT = Path(__file__).resolve().parents[1]
FUNCTION = "int value(void)\n{\n    return 7;\n}\n"
# Counts deliberately retain the frontend's existing LineNumber - 2 convention.
# Numeric markers are the preprocessor's representation of #line directives.
FIXTURES = {
    "simple": ('# 1 "logical-main.c"\n' + FUNCTION, "logical-main.c", 3,
               ("logical-main.c",)),
    "switching": ('# 1 "logical-main.c"\nint value(void) { return 7; }\n'
                  '# 40 "included.h"\nextern int declaration;\n'
                  '# 20 "remapped.c"\nint other(void) { return value(); }\n',
                  "remapped.c", 19, ("logical-main.c", "included.h", "remapped.c")),
    "filename-less": ('# 1 "logical-main.c"\nint value(void) { return 7; }\n'
                      '# 73\nextern int declaration;\n',
                      "logical-main.c", 72, ("logical-main.c",)),
    "final-header": ('# 1 "logical-main.c"\nint value(void) { return 7; }\n'
                     '# 40 "last-header.h"\nextern int declaration;\n',
                     "last-header.h", 39, ("logical-main.c", "last-header.h")),
    "raw": (FUNCTION, None, 3, ()),
}
MODELS = ((2, 2), (2, 4), (4, 4))
MODES = {"no-lines": ("-L",), "lines": (), "debug": ("-g",)}
QUOTED = rb"('(?:[^'\\]|\\.)*')"
SOURCE_MESSAGE = re.compile(rb" mes 4,(-?\d+)," + QUOTED)
DEBUG_FILE = re.compile(rb" mes 13," + QUOTED + rb",(100|132),0")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def executable(path):
    path = path.resolve()
    windows_path = path.with_name(path.name + ".exe")
    if not path.is_file() and windows_path.is_file():
        path = windows_path
    if not path.is_file():
        raise FileNotFoundError("required tool is missing: " + str(path))
    return path


def filename(token):
    value = ast.literal_eval("b" + token.decode("ascii"))
    if not isinstance(value, bytes) or not value.endswith(b"\0") or b"\0" in value[:-1]:
        raise ValueError("filename is not a single NUL-terminated EM string")
    return os.fsdecode(value[:-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True, help="staged ACK prefix")
    parser.add_argument("--compiler", type=Path, help="override the staged C frontend")
    parser.add_argument("--baseline-compiler", type=Path,
                        help="retained unfixed frontend; record its failures and compare code prefixes")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/c-source-metadata")
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    compiler = executable(args.compiler or staging / "lib/ack/em_cemcom.ansi")
    decoder = executable(staging / "lib/ack/em_decode")
    encoder = executable(staging / "lib/ack/em_encode")
    compilers = {"candidate": compiler}
    if args.baseline_compiler:
        compilers["baseline"] = executable(args.baseline_compiler)
    output.mkdir(parents=True, exist_ok=True)
    excluded = BUILD_PRODUCTS + ("bdos.img",)
    if output.is_relative_to(ROOT):
        excluded += (output.relative_to(ROOT).as_posix(),)
    source = source_metadata(ROOT, excluded_paths=excluded)
    tools = {str(path): sha256(path) for path in {encoder, decoder, *compilers.values()}}
    report = {
        "schemaVersion": 1, "status": "running",
        "scope": "ANSI C ms_src filenames and preserved compact code/debug prefixes",
        "limits": ["No target execution or whole-package reproducibility claim.",
                   "Debug N_SO intentionally retains the physical input filename.",
                   "Checkout identity does not establish a retained compiler's build provenance."],
        "sourceCheckout": {key: value for key, value in source.items() if key != "files"},
        "tools": tools, "compilers": {key: str(value) for key, value in compilers.items()},
        "fixtures": {}, "cells": [], "comparisons": [], "commands": [],
    }
    (output / "source-inventory.json").write_text(json.dumps(source, indent=2) + "\n")
    report_path = output / "qualification.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    suffixes = {}
    observations = {}

    def artifact(path):
        return {"path": path.relative_to(output).as_posix(),
                "bytes": path.stat().st_size, "sha256": sha256(path)}

    def run(command, directory, label):
        command = list(map(str, command))
        completed = subprocess.run(command, cwd=output, capture_output=True, timeout=30)
        stdout, stderr = directory / (label + ".stdout"), directory / (label + ".stderr")
        stdout.write_bytes(completed.stdout)
        stderr.write_bytes(completed.stderr)
        report["commands"].append({"command": command, "exitCode": completed.returncode,
                                   "stdout": artifact(stdout), "stderr": artifact(stderr)})
        if completed.returncode:
            raise RuntimeError(label + " exited " + str(completed.returncode))
        return completed.stdout

    def split_source_message(compact, decoded):
        lines = decoded.replace(b"\r\n", b"\n").splitlines()
        matches = [(index, SOURCE_MESSAGE.fullmatch(line)) for index, line in enumerate(lines)
                   if line.startswith(b" mes 4,")]
        if len(matches) != 1 or matches[0][0] != len(lines) - 1 or not matches[0][1]:
            raise ValueError("expected exactly one final ms_src message")
        match = matches[0][1]
        final = lines[-1] + b"\n"
        if final not in suffixes:
            directory = output / "suffixes" / sha(final)
            directory.mkdir(parents=True, exist_ok=True)
            text, binary = directory / "message.e", directory / "message.k"
            # The encoder requires ms_emx first. Compact scalar/string encoding
            # in ms_src is width-independent; remove this known 4/4 header only.
            text.write_bytes(b" mes 2,4,4\n" + final)
            binary.unlink(missing_ok=True)
            run([encoder, text, binary], directory, "encode")
            encoded = binary.read_bytes()
            header = bytes((173, 0, 159, 122, 124, 124, 255))
            if not encoded.startswith(header):
                raise ValueError("invalid encoded compact EM header")
            suffixes[final] = encoded[len(header):]
        suffix = suffixes[final]
        if not suffix or not compact.endswith(suffix):
            raise ValueError("decoded ms_src does not match the final compact bytes")
        return {"lines": int(match[1]), "file": filename(match[2])}, compact[:-len(suffix)], lines[:-1]

    def comparison(label, passed, **details):
        report["comparisons"].append({"name": label, "passed": passed, **details})

    try:
        for fixture, (text, logical, count, logical_debug_files) in FIXTURES.items():
            inputs = [output / "inputs" / fixture / "first.i",
                      output / "inputs" / fixture / "different-location" / "second-input.i"]
            for path in inputs:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode("ascii"))
            report["fixtures"][fixture] = {"inputs": [artifact(path) for path in inputs],
                                           "logicalFile": logical, "lines": count}
            for word, pointer in MODELS:
                model = str(word) + str(pointer)
                size_flag = (f"-Vw{word}.{word}i{word}.{word}p{pointer}.{word}s2.2"
                             f"l4.{word}f4.{word}d8.{word}x8.{word}")
                for mode, flags in MODES.items():
                    for index, path in enumerate(inputs):
                        key = (fixture, model, mode, index)
                        input_argument = path.relative_to(output).as_posix()
                        for role, tool in compilers.items():
                            directory = output / role / fixture / model / mode / str(index)
                            directory.mkdir(parents=True, exist_ok=True)
                            binary, readable = directory / "program.k", directory / "program.e"
                            binary.unlink(missing_ok=True)
                            readable.unlink(missing_ok=True)
                            arguments = [size_flag, *flags, input_argument,
                                         binary.relative_to(output).as_posix()]
                            row = {"id": "/".join(map(str, key)),
                                   "fixture": fixture, "model": model, "mode": mode,
                                   "input": artifact(path), "compiler": role,
                                   "arguments": arguments,
                                   "expectedSource": {"file": logical or input_argument, "lines": count},
                                   "errors": [], "passed": False}
                            report["cells"].append(row)
                            try:
                                run([tool, *arguments], directory, "compile")
                                row["compileExitCode"] = 0
                                compact = binary.read_bytes()
                                decoded = run([decoder, binary], directory, "decode")
                                readable.write_bytes(decoded)
                                actual, prefix, lines = split_source_message(compact, decoded)
                                row.update(actualSource=actual, output=artifact(binary),
                                           decoded=artifact(readable), prefixSha256=sha(prefix))
                                if actual != row["expectedSource"]:
                                    row["errors"].append("ms_src differs from expected logical filename/count")
                                if lines[0] != f" mes 2,{word},{pointer}".encode("ascii"):
                                    row["errors"].append("EM word/pointer widths differ from requested model")
                                debug = [DEBUG_FILE.fullmatch(line) for line in lines]
                                debug = [(filename(match[1]), int(match[2])) for match in debug if match]
                                expected_debug = ([(input_argument, 100)] +
                                                  [(name, 132) for name in logical_debug_files]
                                                  if mode == "debug" else [])
                                row["debugFiles"] = debug
                                if debug != expected_debug:
                                    row["errors"].append("N_SO/N_SOL filenames differ from preserved debug contract")
                                has_lines = any(line.startswith(b" fil ") for line in lines)
                                if has_lines != (mode != "no-lines"):
                                    row["errors"].append("fil instructions disagree with -L/default mode")
                                observations[(role, *key)] = (compact, prefix, lines, actual)
                            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
                                row["errors"].append(str(error))
                            row["passed"] = not row["errors"]
                        if "baseline" in compilers:
                            current = observations.get(("candidate", *key))
                            previous = observations.get(("baseline", *key))
                            label = "/".join(map(str, key))
                            comparison("baseline code/debug prefix: " + label,
                                       bool(current and previous and current[1] == previous[1]))
                            comparison("baseline physical filename: " + label,
                                       bool(previous and previous[3] == {"file": input_argument, "lines": count}))
                    if logical:
                        pair = [observations.get(("candidate", fixture, model, mode, index))
                                for index in range(2)]
                        if mode == "debug":
                            # The old N_SO field is intentionally physical. Remove only that
                            # exact record for this decoded comparison, never all filenames.
                            records = [[line for line in observation[2]
                                        if not (DEBUG_FILE.fullmatch(line) and
                                                DEBUG_FILE.fullmatch(line)[2] == b"100")]
                                       if observation else None for observation in pair]
                            equal = bool(all(pair) and records[0] == records[1] and
                                         pair[0][3] == pair[1][3])
                        else:
                            equal = bool(all(pair) and pair[0][0] == pair[1][0])
                        comparison("two physical inputs: " + "/".join((fixture, model, mode)),
                                   equal, scope="decoded except N_SO" if mode == "debug" else "compact bytes")
            print(fixture + ": checked", flush=True)
        comparison("tools unchanged during qualification",
                   all(sha256(Path(path)) == digest for path, digest in tools.items()))
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        report["fatalError"] = str(error)
    report["summary"] = {}
    for role in compilers:
        rows = [row for row in report["cells"] if row["compiler"] == role]
        report["summary"][role] = {"cells": len(rows), "passed": sum(row["passed"] for row in rows),
                                   "failed": sum(not row["passed"] for row in rows)}
    expected_cells = len(FIXTURES) * len(MODELS) * len(MODES) * 2
    checks = report["comparisons"]
    report["summary"]["comparisons"] = {"checks": len(checks), "passed": sum(row["passed"] for row in checks),
                                          "failed": sum(not row["passed"] for row in checks)}
    report["passed"] = ("fatalError" not in report and
                        report["summary"]["candidate"] == {"cells": expected_cells, "passed": expected_cells, "failed": 0}
                        and all(row["passed"] for row in checks))
    report["status"] = "passed" if report["passed"] else "failed"
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "summary": report["summary"],
                      "receipt": str(report_path)}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
