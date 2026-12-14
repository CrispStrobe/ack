#!/usr/bin/env python3
"""Check exact object-size totals using small, valid uninitialized sections."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MODELS = {"lp64": (8, 8), "llp64": (4, 8), "ilp32": (4, 4), "wasm32": (4, 4)}
CASES = {
    "zero": (0,),
    "one": (1,),
    "ordinary": (17, 3, 5, 96),
    "signed-limit": (0x7fffffff,),
    "high-bit": (0x80000000,),
    "unsigned-limit": (0xffffffff,),
    "sum-high-bit": (0x7fffffff, 1),
    "sum-32bit": (0x80000000, 0x80000000),
    "sum-carry": (0xffffffff, 2),
    "mixed": (0x12345678, 0, 0xfedcba98, 1),
    "64-sections": (0xffffffff,) * 64,
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fixture(sizes):
    # Each relocatable section starts at zero and is entirely uninitialized.
    # The file contains only a classic ACK header and section table, even
    # when its declared target storage is large. MAXSECT is 64 in h/out.h.
    offset = 20 + 20 * len(sizes)
    header = struct.pack("<6H2I", 0x202, 0, 4, len(sizes), 0, 0, 0, 0)
    sections = b"".join(struct.pack("<5I", 0, size, offset, 0, 1) for size in sizes)
    return header + sections


def expected_line(sizes):
    # Python's unbounded integer sum is independent of the C host's widths.
    total = sum(sizes)
    return "+".join(str(size) for size in sizes) + f" = {total} = 0x{total:x}\n"


def exercise(command, work, *, baseline_long_bytes=None):
    results = {}
    mismatches = set()

    def run(label, names, expected, totals):
        result = subprocess.run([*command, *names], cwd=work, timeout=30,
                                capture_output=True, text=True)
        results[label] = {"exit": result.returncode, "stdout": result.stdout,
                          "stderr": result.stderr, "expected": expected}
        if result.returncode or result.stderr:
            raise ValueError(f"{label}: asize failed: {result}")
        if result.stdout != expected:
            mismatches.add(label)
        should_differ = (baseline_long_bytes == 4
                         and any(total > 0x7fffffff for total in totals))
        if (result.stdout != expected) != should_differ:
            raise ValueError(f"{label}: unexpected size output: {result.stdout!r}")

    for label, sizes in CASES.items():
        (work / (label + ".o")).write_bytes(fixture(sizes))
        run(label, [label + ".o"], expected_line(sizes), [sum(sizes)])
    (work / "a.out").write_bytes(fixture(CASES["ordinary"]))
    run("default-input", [], expected_line(CASES["ordinary"]), [sum(CASES["ordinary"])])
    # A large first input must not contaminate the next file's accumulator.
    labels = ("sum-carry", "ordinary", "zero")
    run("multiple-inputs", [label + ".o" for label in labels],
        "".join(label + ".o: " + expected_line(CASES[label]) for label in labels),
        [sum(CASES[label]) for label in labels])
    return {"checks": results, "checkCount": len(results),
            "expectedPredecessorMismatches": sorted(mismatches)}


def build(args, work, source, name):
    wasm = args.model == "wasm32"
    long_bytes, pointer_bytes = MODELS[args.model]
    model = work / "model.h"
    model.write_text(f'_Static_assert(sizeof(long) == {long_bytes} && '
                     f'sizeof(void*) == {pointer_bytes}, "wrong host model");\n',
                     encoding="ascii")
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-include", str(model),
             "-Ih", "-Imodules/src/object"]
    if args.model == "ilp32":
        flags.append("-m32")
    if args.sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    if wasm:
        flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
    target = work / (name + (".js" if wasm else ".exe"))
    subprocess.run([args.cc, *flags, str(source), "modules/src/object/rd.c",
                    "modules/src/object/rd_bytes.c", "-o", str(target)],
                   cwd=ROOT, check=True, timeout=180)
    return ["node", str(target)] if wasm else [str(target)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asize", type=Path, help="Use an installed native asize without rebuilding it")
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--cc")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--baseline-ref", help="Build this original Git revision's asize for before/after controls")
    parser.add_argument("--output", type=Path, default=Path(".obj/asize.json"))
    args = parser.parse_args()
    if args.asize:
        if args.model or args.cc or args.sanitize or args.baseline_ref:
            parser.error("--asize cannot be combined with component-build options")
    elif not args.model or not args.cc:
        parser.error("use --asize or both --model and --cc")
    report = {"schema": "ack-asize/1", "model": args.model or "installed",
              "runner": platform.platform(), "sanitized": args.sanitize, "passed": False,
              "fixtures": {name: {"bytes": len(fixture(sizes)), "sha256": sha(fixture(sizes)),
                                  "sectionCount": len(sizes), "total": str(sum(sizes))}
                           for name, sizes in CASES.items()}}
    try:
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary).resolve()
            if args.asize:
                tool = args.asize.resolve(strict=True)
                report["installedTool"] = {"path": str(tool), "sha256": sha(tool.read_bytes())}
                command = [str(tool)]
            else:
                report["compiler"] = subprocess.check_output(
                    [args.cc, "--version"], text=True).splitlines()[0]
                source = ROOT / "util/amisc/asize.c"
                report["sourceSha256"] = sha(source.read_bytes())
                command = build(args, work, source, "asize")
            report["candidate"] = exercise(command, work)
            if args.baseline_ref:
                source = work / "asize-before.c"
                data = subprocess.check_output(["git", "show", args.baseline_ref + ":util/amisc/asize.c"],
                                               cwd=ROOT)
                source.write_bytes(data)
                report["predecessor"] = {"ref": args.baseline_ref, "sourceSha256": sha(data)}
                command = build(args, work, source, "asize-before")
                report["predecessor"].update(exercise(
                    command, work, baseline_long_bytes=MODELS[args.model][0]))
            report["passed"] = True
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['model']}: {report['candidate']['checkCount']} exact asize output checks passed")


if __name__ == "__main__":
    main()
