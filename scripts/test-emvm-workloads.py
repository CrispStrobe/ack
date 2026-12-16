#!/usr/bin/env python3
"""Compare EMVM multiplication choices on C, Pascal and Modula-2 programs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import statistics
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
VM = runpy.run_path(str(ROOT / "scripts/test-emvm-strength-reduction.py"))
CASES = ROOT / "tests/emvm/workloads"
BATCH = 64
ROUNDS = 12


def expected_outputs():
    # Calculate in Python integers. Only the two unsigned C totals wrap.
    data = bytes(range(256)) * 2
    signal = [0, 0] + [i % 37 for i in range(512)]
    return {
        "hash.c": sum(x * pow(31, i, 65536) for i, x in enumerate(reversed(data))) % 65536,
        "raster.c": sum(63 * y + y % 63 for y in range(256)) % 65536,
        "filter.p": sum((3 * a + 10 * b + 3 * c) // 16
                        for a, b, c in zip(signal, signal[1:], signal[2:])),
        "temps.mod": sum(c * 9 // 5 + 32 for c in range(160)),
    }


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure(stage, vm, work):
    env = dict(os.environ, ACKDIR=str(stage), UBSAN_OPTIONS="halt_on_error=1")
    wrapping = "-EGO-M" + str(stage / "share/ack/ego/emvm.descr")
    profiles = {
        "default": ["-memvm"],
        "direct": ["-memvm-mul"],
        "wrapping": ["-memvm", wrapping],
        "both": ["-memvm-mul", wrapping],
    }
    counter = VM["instrument"](work)  # generates optab.h for both builds
    timer = work / "timer"
    src = ROOT / "util/emvm"
    subprocess.run(["gcc", "-std=c99", "-O2", "-I.", "-I", src, f"-DBATCH_SIZE={BATCH}",
                    ROOT / "tests/emvm/time-batch.c", src / "emvm.c", "-o", timer],
                   cwd=work, check=True)

    def run(*cmd):
        return subprocess.run(cmd, env=env, cwd=work, capture_output=True, timeout=30)

    rows = []
    for name, value in expected_outputs().items():
        shutil.copyfile(CASES / name, work / name)
        expected = f"{value}\n"
        for level in (0, 3, 4):
            cases = {}
            for profile, flags in profiles.items():
                if level == 0 and profile != "default":
                    continue
                image = work / f"{profile}.out"
                image.unlink(missing_ok=True)
                build = run(stage / "bin/ack", *flags, f"-O{level}", "-Q", name, "-o", image)
                counts = re.findall(rb"^strength reductions:\s*(\d+)$", build.stderr, re.M)
                if (build.returncode or not image.is_file() or b"runtime error:" in build.stderr
                        or len(counts) != int(level >= 3)):
                    raise ValueError(f"{name}: invalid build or missing optimizer report: {build}")
                (work / "emvm.gcda").unlink(missing_ok=True)
                for runner in (vm, counter):
                    result = run(runner, image)
                    if (result.returncode, result.stdout, result.stderr) != (0, expected.encode(), b""):
                        raise ValueError(f"{name} -O{level} {profile}: expected {value}, got {result}")
                cases[profile] = dict(sha256=digest(image), bytes=image.stat().st_size,
                                      reductions=int(counts[0]) if counts else None,
                                      dispatches=VM["dispatches"](work), batchCpuNs=[])

            if level == 0:
                # A timer that ignores the program's output cannot qualify results.
                invalid = run(timer, work / "default.out", f"{value + 1}\n")
                if invalid.returncode != 1 or b"incorrect VM result" not in invalid.stderr:
                    raise ValueError(f"{name}: wrong-output control failed: {invalid}")
            # Rotate the first profile in each round. No thresholds on shared CI.
            order = list(cases)
            for _ in range(ROUNDS):
                for profile in order:
                    result = run(timer, work / f"{profile}.out", expected)
                    if result.returncode or result.stderr or int(result.stdout) <= 0:
                        raise ValueError(f"{name} -O{level} {profile}: invalid timing: {result}")
                    cases[profile]["batchCpuNs"].append(int(result.stdout))
                order = order[1:] + order[:1]
            for profile, case in cases.items():
                ns = statistics.median(case["batchCpuNs"]) / BATCH
                case["medianCpuNsPerRun"] = ns
                print(f"{name} -O{level} {profile}: {case['bytes']} bytes, "
                      f"{case['dispatches']} dispatches, {ns:.0f} ns/run")
            rows.append(dict(source=name, sourceSha256=digest(CASES / name), expected=value,
                             level=level, profiles=cases))
    return dict(schemaVersion=1, os=platform.system(), machine=platform.machine(),
                gcc=subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0],
                timerSha256=digest(timer), runnerSha256=digest(vm),
                clock="CLOCK_PROCESS_CPUTIME_ID", batchSize=BATCH, rounds=ROUNDS, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--emvm", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        report = measure(args.staging.resolve(), args.emvm.resolve(), Path(tmp))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
