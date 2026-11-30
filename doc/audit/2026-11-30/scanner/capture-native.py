#!/usr/bin/env python3
"""Reproduce integer-scanner failure and repair from immutable Git sources.

Run from any directory. Compiler products, snapshots and logs go under .obj;
the script never changes tracked sources, the index, or refs. Both phases use
the candidate's regression fixture and production-wrapper adapter.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / ".git").exists())
OUT = ROOT / ".obj/scanner-native-evidence"
DEFAULT_BASELINE = "5ae409d220c5af8ed5e9cad5291fbf6a59e7e54b"
DEFAULT_CANDIDATE = "d8952999d1a78b816b1d2c5fe4118aa2fb59b38f"
SOURCES = [
    "lang/cem/libcc.ansi/core/scanf/doscan.c",
    "lang/cem/libcc.ansi/core/scanf/sscanf.c",
    "lang/cem/libcc.ansi/core/scanf/vfscanf.c",
    "lang/cem/libcc.ansi/core/scanf/fscanf.c",
    "lang/cem/libcc.ansi/core/scanf/doscan.h",
    "lang/cem/libcc.ansi/core/stdlib/strtol.c",
]
FIXTURES = ["tests/inttypes/scanf-fields.c", "tests/inttypes/native-scanf.c"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, timeout=30)


def resolve(ref):
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def command(args, cwd, stem, environment=None):
    args = list(map(str, args))
    extra = environment or {}
    started = time.monotonic()
    try:
        result = subprocess.run(args, cwd=cwd, env=dict(os.environ, **extra),
                                capture_output=True, timeout=60)
        stdout, stderr, status = result.stdout, result.stderr, result.returncode
        timed_out = False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, status = error.stdout or b"", error.stderr or b"", None
        timed_out = True
    stdout_path, stderr_path = Path(str(stem) + ".stdout"), Path(str(stem) + ".stderr")
    stdout_path.write_bytes(stdout)
    stderr_path.write_bytes(stderr)
    return {
        "argv": args, "cwd": str(cwd), "environment_overrides": extra,
        "timeout_seconds": 60, "timed_out": timed_out, "exit_status": status,
        "elapsed_seconds": round(time.monotonic() - started, 6),
        "stdout": stdout.decode("utf-8", errors="replace"),
        "stderr": stderr.decode("utf-8", errors="replace"),
        "stdout_file": str(stdout_path.relative_to(ROOT)),
        "stderr_file": str(stderr_path.relative_to(ROOT)),
        "stdout_sha256": digest(stdout), "stderr_sha256": digest(stderr),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-ref", default=DEFAULT_BASELINE)
    parser.add_argument("--candidate-ref", default=DEFAULT_CANDIDATE)
    parser.add_argument("--cc", default=os.environ.get("CC", "cc"))
    options = parser.parse_args()
    baseline, candidate = resolve(options.baseline_ref), resolve(options.candidate_ref)
    cc = shlex.split(options.cc)
    if not cc or not shutil.which(cc[0]):
        raise SystemExit("C compiler unavailable")
    compiler = Path(shutil.which(cc[0])).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    abi_source = OUT / "host-abi.c"
    abi_source.write_text('#include <stdio.h>\nint main(void) {\n'
                          'printf("%lu %lu %lu %lu\\n", (unsigned long)sizeof(int), '
                          '(unsigned long)sizeof(long), (unsigned long)sizeof(void *), '
                          '(unsigned long)sizeof(long long)); return 0; }\n')
    abi_binary = OUT / "host-abi"
    abi_compile = command(cc + ["-std=c99", abi_source, "-o", abi_binary], OUT, OUT / "abi-compile")
    if abi_compile["exit_status"] != 0:
        raise SystemExit("Host ABI probe compilation failed; inspect .obj/scanner-native-evidence")
    abi_run = command([abi_binary], OUT, OUT / "abi-run")
    if abi_run["exit_status"] != 0:
        raise SystemExit("Host ABI probe execution failed")
    word, long_, pointer, longlong = map(int, abi_run["stdout"].split())
    if longlong != 8:
        raise SystemExit("This receipt requires eight-byte long long")
    minimal_bytes = (HERE / "minimal.c").read_bytes()
    metadata = {
        "schema": "ack-scanner-before-after-v2",
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "baseline_commit": baseline,
        "baseline_tree": git("rev-parse", baseline + "^{tree}").decode().strip(),
        "candidate_commit": candidate,
        "candidate_tree": git("rev-parse", candidate + "^{tree}").decode().strip(),
        "fixture_commit": candidate,
        "source_policy": "All production sources and fixtures are materialized with git show at the recorded immutable commits; no working-tree code is compiled.",
        "scope": "Production integer scanf entry points and repository strto algorithms, host FILE/varargs ABI, ASan+UBSan; this is not target execution.",
        "host": {"system": platform.system(), "release": platform.release(),
                 "machine": platform.machine(), "byteorder": sys.byteorder,
                 "int_bytes": word, "long_bytes": long_, "pointer_bytes": pointer,
                 "long_long_bytes": longlong, "abi_compile": abi_compile, "abi_run": abi_run},
        "compiler": {"argv": cc, "resolved_path": str(compiler),
                     "binary_sha256": digest(compiler.read_bytes()),
                     "version": subprocess.check_output(cc + ["--version"], timeout=30).decode(),
                     "target": subprocess.check_output(cc + ["-dumpmachine"], timeout=30).decode().strip()},
        "minimal_reproducer": {"path": str((HERE / "minimal.c").relative_to(ROOT)),
                               "sha256": digest(minimal_bytes), "bytes": len(minimal_bytes)},
        "capture_script_sha256": digest(Path(__file__).read_bytes()),
        "phases": {},
    }
    flags = ["-std=c99", "-g", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
             "-DNATIVE_SCANF", "-DACKCONF_WANT_STDIO=1", "-DACKCONF_WANT_STDIO_FLOAT=0",
             "-D_EM_WSIZE=" + str(word), "-D_EM_LSIZE=" + str(long_),
             "-D_EM_PSIZE=" + str(pointer), "-D_EM_LLSIZE=8",
             "-Dstrtol=ack_test_strtol", "-Dstrtoul=ack_test_strtoul",
             "-Dstrtoll=ack_test_strtoll", "-Dstrtoull=ack_test_strtoull"]
    for phase, commit in (("baseline", baseline), ("candidate", candidate)):
        directory = OUT / phase
        snapshot, run_dir = directory / "repo", directory / "run"
        run_dir.mkdir(parents=True, exist_ok=True)
        if list(run_dir.iterdir()):
            raise SystemExit("Run directory is not empty: " + str(run_dir))
        phase_record = {"production_commit": commit, "sources": {}, "tests": {}}
        for name in SOURCES + FIXTURES:
            source_commit = candidate if name in FIXTURES else commit
            content = git("show", source_commit + ":" + name)
            target = snapshot / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            phase_record["sources"][name] = {
                "commit": source_commit, "git_blob": git("rev-parse", source_commit + ":" + name).decode().strip(),
                "sha256": digest(content), "bytes": len(content),
                "snapshot_path": str(target.relative_to(ROOT)),
            }
        minimal = directory / "minimal.c"
        minimal.write_bytes(minimal_bytes)
        for name, source in (("full", snapshot / FIXTURES[0]), ("minimal", minimal)):
            binary = directory / ("scanf-" + name)
            args = cc + flags + [source, snapshot / FIXTURES[1], snapshot / SOURCES[0],
                                 snapshot / SOURCES[5], "-o", binary]
            compile_record = command(args, run_dir, directory / (name + "-compile"))
            test = {"compile": compile_record, "source_sha256": digest(source.read_bytes())}
            if compile_record["exit_status"] == 0:
                test["binary_sha256"] = digest(binary.read_bytes())
                test["binary_bytes"] = binary.stat().st_size
                test["run"] = command([binary], run_dir, directory / (name + "-run"),
                                      {"ASAN_OPTIONS": "detect_leaks=0"})
                print(phase, name, "exit", test["run"]["exit_status"],
                      test["run"]["stdout"].strip().splitlines()[-1:])
            phase_record["tests"][name] = test
        phase_record["run_directory_entries_after_tests"] = sorted(p.name for p in run_dir.iterdir())
        metadata["phases"][phase] = phase_record

    valid = True
    for phase in ("baseline", "candidate"):
        for name in ("full", "minimal"):
            test = metadata["phases"][phase]["tests"][name]
            run = test.get("run", {})
            valid &= (test["compile"]["exit_status"] == 0 and not run.get("timed_out", True)
                      and run.get("stderr") == "" and run.get("exit_status") == (1 if phase == "baseline" else 0))
        valid &= not metadata["phases"][phase]["run_directory_entries_after_tests"]
    before = metadata["phases"]["baseline"]["tests"]
    after = metadata["phases"]["candidate"]["tests"]
    failed = re.search(r"ACK integer scanf fields: ([1-9][0-9]*) failures in ([0-9]+) checks\n$",
                       before["full"].get("run", {}).get("stdout", ""))
    passed = re.fullmatch(r"ACK integer scanf fields: ([0-9]+) checks passed\n",
                          after["full"].get("run", {}).get("stdout", ""))
    valid &= bool(failed and passed and failed.group(2) == passed.group(1))
    valid &= before["minimal"].get("run", {}).get("stdout") == "result=2 value=0 count=512 next=0\n"
    valid &= after["minimal"].get("run", {}).get("stdout") == "result=2 value=1 count=601 next=Z\n"
    metadata["oracle"] = {"passed": bool(valid), "expected_baseline_minimal": "result=2 value=0 count=512 next=0\n",
                          "expected_candidate_minimal": "result=2 value=1 count=601 next=Z\n",
                          "baseline_failures": int(failed.group(1)) if failed else None,
                          "checks_per_full_execution": int(passed.group(1)) if passed else None}
    receipt = OUT / "before-after.json"
    receipt.write_text(json.dumps(metadata, indent=2) + "\n")
    print("receipt:", receipt)
    if not valid:
        raise SystemExit("Before/after oracle failed; see preserved receipt and logs")


if __name__ == "__main__":
    main()
