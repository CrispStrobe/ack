#!/usr/bin/env python3
"""Rehash retained bundles and replay the recorded i51 assembly comparisons."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile

sys.dont_write_bytecode = True


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--output", type=Path, help="optional replay report")
    args = parser.parse_args()
    evidence = Path(__file__).resolve().parent
    native_report = json.loads((evidence / "native-output-audit.json").read_text())
    revision = native_report["compilerRevision"]
    oracle = native_report["oracleRevision"]

    def git(source, path):
        return subprocess.check_output(["git", "-C", str(args.repository), "show", source + ":" + path], timeout=30)

    def bundle(name):
        inventory = json.loads((evidence / (name + "-inventory.json")).read_text())
        path = evidence / (name + ".tar.gz")
        require(path.stat().st_size == inventory["bytes"] and sha(path.read_bytes()) == inventory["sha256"], "bundle identity differs")
        with tarfile.open(path, "r:gz") as archive:
            members = archive.getmembers()
            require(len(members) == len({row.name for row in members}), "duplicate bundle member")
            for row in members:
                path = PurePosixPath(row.name)
                require(row.isfile() and not path.is_absolute() and ".." not in path.parts, "unsafe retained member")
            files = {row.name: archive.extractfile(row).read() for row in members}
        expected = inventory["files"]
        require(set(files) == {row["path"] for row in expected}, "bundle membership differs")
        for row in expected:
            require(len(files[row["path"]]) == row["bytes"] and sha(files[row["path"]]) == row["sha256"], "bundle byte hash differs")
        require(sha(json.dumps(expected, sort_keys=True, separators=(",", ":")).encode()) == inventory["inventorySha256"],
                "bundle inventory digest differs")
        return files

    native = bundle("native-output")
    hosted = bundle("hosted-output")
    relocation = bundle("relocation-receipts")
    for label, source in (("before", revision), ("after", oracle)):
        require((evidence / ("oracle-" + label + ".py")).read_bytes() == git(source, "scripts/test-i51-output.py"),
                "oracle snapshot differs from pinned source")
    spec = importlib.util.spec_from_file_location("retained_fixed_oracle", evidence / "oracle-after.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    require(len(native_report["outputs"]) == 12 and len(native_report["corruptions"]) == 6, "native observation count differs")
    for row in native_report["outputs"]:
        raw = native[row["assembly"]]
        require(sha(raw) == row["assemblySha256"] and len(raw) == row["assemblyBytes"], "native assembly bytes differ")
        require(gate.code_window_checks(raw, row["mode"], row["backendArguments"]) == row["checks"]
                and all(row["checks"].values()), "native placement replay failed")
    for row in native_report["corruptions"]:
        raw = native[row["path"]]
        require(sha(raw) == row["sha256"] and len(raw) == row["bytes"], "corrupted bytes differ")
        require(gate.code_window_checks(raw, "default", ["-c"]) == row["fixedChecks"]
                and row["fixedChecks"]["instructionsInText"] is False, "corruption replay failed")
    report = json.loads(hosted["qualification.json"])
    modes = ("default", "no-peephole", "legacy")
    stems = ("c-arithmetic", "c-arrays", "pascal-arithmetic", "pascal-arrays", "modula2-arithmetic",
             "modula2-arrays", "basic-arithmetic", "basic-branches", "integer-core", "integer-arrays", "i51-float-output",
             "large-procedure", "code-window", "code-window-library")
    expected = {(name + "-O" + str(opt), mode) for name in stems for opt in (0, 1) for mode in modes}
    expected |= {("malformed-em", mode) for mode in modes}
    require(len(report["cases"]) == 87 and {(row["id"], row["mode"]) for row in report["cases"]} == expected,
            "hosted case membership differs")
    windows = large = negative = 0
    for row in report["cases"]:
        prefix = row["id"] + "/" + row["mode"] + "/"
        native_assembly, hosted_assembly = (hosted[prefix + name + ".stdout.bin"] for name in ("native", "wasm"))
        require(native_assembly == hosted_assembly and sha(native_assembly) == row["assemblySha256"]
                and len(native_assembly) == row["assemblyBytes"], "retained assembly comparison differs")
        require(hosted[prefix + "native.stderr.bin"] == hosted[prefix + "wasm.stderr.bin"], "retained diagnostics differ")
        require(sha(hosted[row["id"] + "/input.m"]) == row["inputSha256"], "retained EM input differs")
        wasm = json.loads(hosted[prefix + "wasm.json"])
        require(wasm == row["wasm"] and wasm["aborted"] is False and wasm["crash"] is None and row["passed"] is True,
                "recorded hosted status differs")
        is_negative = row["id"] == "malformed-em"
        require(wasm["exitCode"] == (1 if is_negative else 0), "hosted exit does not match fixture")
        if is_negative:
            negative += 1
        elif not row["source"].startswith("generated:"):
            suffix = PurePosixPath(row["source"]).suffix
            require(hosted[row["id"] + "/main" + suffix] == git(revision, row["source"]), "fixture differs from pinned source")
        if row["id"].startswith("large-procedure"):
            require(len(native_assembly) > 32768, "large buffer coverage was lost")
            large += 1
        if "codeWindowChecks" in row:
            for host, raw in (("native", native_assembly), ("wasm", hosted_assembly)):
                checks = gate.code_window_checks(raw, row["mode"], row["backendArguments"])
                require(checks == row["codeWindowChecks"][host] and all(checks.values()), "retained code-window check differs")
            windows += 1
    require((windows, large, negative) == (12, 6, 3), "specialized case counts differ")
    result = {"status": "passed", "sourceRevision": revision, "oracleRevision": oracle,
              "nativeOutputFilesRehashed": len(native), "hostedOutputFilesRehashed": len(hosted),
              "relocationReceiptFilesRehashed": len(relocation), "nativePlacementCasesReplayed": 12,
              "actualOutputCorruptionsReplayed": 6, "hostedAssemblyAndDiagnosticComparisonsReplayed": 87,
              "hostedCodeWindowCasesReplayed": windows, "largeBufferCasesReplayed": large,
              "malformedEmCasesReplayed": negative,
              "scope": "Retained-byte replay only; does not execute compiler, Node or target applications"}
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
