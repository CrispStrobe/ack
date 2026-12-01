#!/usr/bin/env python3
"""Check logical C source records in the actual staged Algol support archives.

This inspects the 21 C members of each EM24/EM44 liba68s.a, without rebuilding
them. Line counts are observations, not an oracle. No Pascal implementation,
target execution or whole-package reproducibility claim is made.
"""

import argparse
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from brickwright_provenance import BUILD_PRODUCTS, sha256, source_metadata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lang.a68s.runtime import source_groups

MODELS = ("em24", "em44")
TIMEOUT = 30
SOURCE_MESSAGE = re.compile(rb" mes 4,(-?\d+),('(?:[^'\\]|\\.)*')")


def executable(path):
    windows_path = path.with_name(path.name + ".exe")
    if not path.is_file() and windows_path.is_file():
        path = windows_path
    if not path.is_file():
        raise FileNotFoundError("required staged tool is missing: " + str(path))
    return path


def file_info(path, relative_to=None):
    return {"path": path.relative_to(relative_to).as_posix() if relative_to else str(path),
            "bytes": path.stat().st_size, "sha256": sha256(path)}


def source_record(decoded):
    lines = decoded.replace(b"\r\n", b"\n").splitlines()
    messages = [(index, SOURCE_MESSAGE.fullmatch(line)) for index, line in enumerate(lines)
                if line.startswith(b" mes 4,")]
    if len(messages) != 1 or messages[0][0] != len(lines) - 1 or not messages[0][1]:
        raise ValueError("expected exactly one final ms_src message")
    match = messages[0][1]
    value = ast.literal_eval("b" + match[2].decode("ascii"))
    if not isinstance(value, bytes) or not value.endswith(b"\0") or b"\0" in value[:-1]:
        raise ValueError("ms_src filename is not a single NUL-terminated EM string")
    return {"file": os.fsdecode(value[:-1]), "lines": int(match[1])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "qualification.json"
    if receipt.exists():
        parser.error("--output already contains a receipt; choose a new directory to preserve it")
    report = {"schemaVersion": 1, "status": "running", "passed": False,
              "scope": "Logical C ms_src filenames in staged EM24/EM44 liba68s.a members",
              "limits": ["Observed line counts are not independently validated.",
                         "Checkout identity does not establish staged archives' build provenance."],
              "staging": str(staging), "testSha256": sha256(Path(__file__)),
              "timeoutSeconds": TIMEOUT, "expectedMembers": 42,
              "tools": {}, "archives": {}, "cells": [], "commands": [], "errors": []}

    def save():
        receipt.write_text(json.dumps(report, indent=2) + "\n")

    def run(argv, stdout, stderr):
        command = {"argv": [str(arg) for arg in argv], "cwd": str(output),
                   "exitCode": None, "timedOut": False}
        report["commands"].append(command)
        stdout_data, stderr_data = b"", b""
        try:
            result = subprocess.run(command["argv"], cwd=output, capture_output=True,
                                    timeout=TIMEOUT)
            stdout_data, stderr_data = result.stdout, result.stderr
            command["exitCode"] = result.returncode
        except subprocess.TimeoutExpired as error:
            stdout_data, stderr_data = error.stdout or b"", error.stderr or b""
            command["timedOut"] = True
            raise RuntimeError("command exceeded %d seconds" % TIMEOUT) from error
        except OSError as error:
            command["error"] = str(error)
            raise
        finally:
            stdout.write_bytes(stdout_data)
            stderr.write_bytes(stderr_data)
            command.update(stdout=file_info(stdout, output), stderr=file_info(stderr, output))
            save()
        if command["exitCode"]:
            raise RuntimeError("command failed with exit %d: %s" % (result.returncode, argv[0]))
        return stdout_data

    save()
    try:
        excluded = BUILD_PRODUCTS + ("bdos.img",)
        if output.is_relative_to(ROOT):
            excluded += (output.relative_to(ROOT).as_posix(),)
        source = source_metadata(ROOT, excluded_paths=excluded)
        (output / "source-inventory.json").write_text(json.dumps(source, indent=2) + "\n")
        report["sourceCheckout"] = {key: value for key, value in source.items() if key != "files"}
        report["sourceInventory"] = file_info(output / "source-inventory.json", output)
        names = source_groups()["CFILES"] + ["ini.c"]
        members = [Path(name).with_suffix(".o").name for name in names]
        if len(names) != 21 or len(set(names)) != 21 or len(set(members)) != 21:
            raise ValueError("expected exactly 21 distinct C sources and archive member names")
        if any(Path(name).name != name or not name.endswith(".c") for name in names):
            raise ValueError("unexpected C support source name")
        tools = {"aal": executable(staging / "bin/aal"),
                 "em_decode": executable(staging / "lib/ack/em_decode")}
        report["tools"] = {name: file_info(path) for name, path in tools.items()}
        for model in MODELS:
            archive = staging / "share/ack" / model / "liba68s.a"
            report["archives"][model] = file_info(archive)
            directory = output / model
            directory.mkdir(parents=True, exist_ok=True)
            listing = run([tools["aal"], "t", archive], directory / "list.stdout",
                          directory / "list.stderr").decode("ascii").splitlines()
            for name, member in zip(names, members):
                expected = "lang/a68s/liba68s/" + name
                row = {"id": model + "/" + member, "model": model, "member": member,
                       "expectedSource": {"file": expected}, "passed": False, "errors": []}
                report["cells"].append(row)
                cell_dir = directory / member
                cell_dir.mkdir(parents=True, exist_ok=True)
                compact, decoded = cell_dir / "member.k", cell_dir / "member.e"
                try:
                    row["source"] = file_info(ROOT / expected, ROOT)
                    # aal p can return zero for a missing member; validate the listing first.
                    if listing.count(member) != 1:
                        raise ValueError("expected exactly one archive member named " + member)
                    run([tools["aal"], "p", archive, member], compact, cell_dir / "extract.stderr")
                    row["compact"] = file_info(compact, output)
                    data = run([tools["em_decode"], compact], decoded, cell_dir / "decode.stderr")
                    row["decoded"] = file_info(decoded, output)
                    row["actualSource"] = source_record(data)
                    if row["actualSource"]["file"] != expected:
                        row["errors"].append("ms_src filename differs from logical repository source")
                except (OSError, ValueError, RuntimeError, SyntaxError) as error:
                    row["errors"].append(str(error))
                row["passed"] = not row["errors"]
                save()
            print(model + ": inspected 21 C members", flush=True)
        for item in [*report["tools"].values(), *report["archives"].values()]:
            if sha256(Path(item["path"])) != item["sha256"]:
                report["errors"].append("input changed during inspection: " + item["path"])
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        report["errors"].append(str(error))
    rows = report["cells"]
    report["summary"] = {"expectedMembers": 42, "members": len(rows),
                         "passed": sum(row["passed"] for row in rows),
                         "failed": sum(not row["passed"] for row in rows)}
    report["passed"] = (not report["errors"] and len(rows) == 42
                        and all(row["passed"] for row in rows))
    report["status"] = "passed" if report["passed"] else "failed"
    save()
    print(json.dumps({"status": report["status"], "summary": report["summary"],
                      "errors": report["errors"], "receipt": str(receipt)}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
