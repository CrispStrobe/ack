#!/usr/bin/env python3
"""Qualify full-EM unsigned integer conversion with independent byte oracles."""

import argparse
from itertools import product
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

# Use the same EM entry/exit convention, byte declarations, model definitions
# and source identity as the existing exact64 suites and public Wasm replay.
em = runpy.run_path(str(Path(__file__).with_name("em64-values.py")))
MODELS, raw, require = em["MODELS"], em["raw"], em["require"]
sha256, ROOT = em["sha256"], em["ROOT"]
ROUTES = ("plain", "em_opt", "em_opt2")
ILLEGAL = "Illegal instruction"


def source_identity():
    result = em["source_metadata"](ROOT, excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in result.items() if key != "files"}


def valid_program(model, source_size, dest_size, wrong_bit=None):
    word = MODELS[model][0]
    declarations = [f"srcsize\n con {source_size}\ndstsize\n con {dest_size}\n"]
    body, oracle = [], []
    bits = 8 * source_size
    values = {0, 1, 0xFEDCBA9876543210 % (1 << bits), (1 << bits) - 1}
    for bit in (15, 16, 31, 32, 53, 63):
        if bit < bits:
            values.update(((1 << bit) - 1, 1 << bit, (1 << bit) + 1))
    for index, value in enumerate(sorted(values)):
        result = value % (1 << (8 * dest_size))
        fixture_result = result if wrong_bit is None else result ^ (1 << wrong_bit)
        declarations += [raw(f"a{index}", value, source_size),
                         raw(f"e{index}", fixture_result, dest_size)]
        oracle.append({"operandHex": value.to_bytes(source_size, "little").hex(),
                       "expectedHex": result.to_bytes(dest_size, "little").hex()})
        # Stack sentinel below the operand checks the exact stack effect.
        # Variables exercise the interpreter even when folding an immediate
        # same-width CUU would otherwise erase the instruction.
        for sizes in (" loe srcsize\n loe dstsize\n", f" loc {source_size}\n loc {dest_size}\n"):
            body.append(f" loc 1234\n lae a{index}\n loi {source_size}\n" + sizes +
                        f" cuu\n lae e{index}\n loi {dest_size}\n cms {dest_size}\n zne *1\n"
                        f" loc 1234\n cmi {word}\n zne *1\n")
    return em["prefix"](model) + "".join(declarations) + em["finish"]("".join(body)), oracle


def invalid_program(model, widths, literal=False):
    declarations, body = [], [" zer 16\n"]
    for index, (source_size, dest_size) in enumerate(zip(widths, widths[1:])):
        if literal:
            body.append(f" loc {source_size}\n loc {dest_size}\n cuu\n")
        else:
            declarations.append(f"s{index}\n con {source_size}\nd{index}\n con {dest_size}\n")
            body.append(f" loe s{index}\n loe d{index}\n cuu\n")
    return em["prefix"](model) + "".join(declarations) + em["finish"]("".join(body))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--interpreter", type=Path, help="override the staged em_int")
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="prove old wide-CUU refusal on identical linked images")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    lib = args.staging.resolve() / "lib/ack"
    interpreter = (args.interpreter or lib / "em_int").resolve()
    baseline = args.baseline_interpreter.resolve() if args.baseline_interpreter else None
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    require(not any(output.iterdir()), "use a fresh evidence directory")
    work = output / "run"
    work.mkdir()
    env = dict(os.environ, TMPDIR=str(work), TMP=str(work))
    tools = [lib / name for name in ("em_encode", "em_opt", "em_opt2", "em_ass")]
    tools += [interpreter] + ([baseline] if baseline else [])
    fingerprints = {str(path): sha256(path) for path in tools}
    report = {"schemaVersion": 1, "status": "running", "sourceCheckout": source_identity(),
              "tools": fingerprints, "oracles": {}, "runtimeCases": [], "checks": []}

    def command(argv):
        return subprocess.run(argv, cwd=work, env=env, capture_output=True, timeout=30)

    def build(name, source, route):
        text, compact, image = (output / (name + suffix) for suffix in (".e", ".k", ".out"))
        text.write_text(source)
        steps = [([lib / "em_encode", text, compact], None)]
        if route != "plain":
            optimized = output / (name + ".m")
            steps.append(([lib / route, compact], optimized))
            compact = optimized
        steps.append(([lib / "em_ass", "-sx", "-o", image, compact], None))
        for argv, stdout_file in steps:
            result = command(argv)
            require(result.returncode == 0, f"{name} {argv[0].name}: {result.stderr.decode(errors='replace')}")
            if stdout_file:
                stdout_file.write_bytes(result.stdout)
        return image

    def check_run(name, runner, image, status, diagnostic):
        result = command([runner, "-n1000000", image])
        stderr = result.stderr.decode(errors="replace")
        ok = (result.returncode == status and result.stdout == b"" and
              (diagnostic in stderr if diagnostic else not stderr))
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stdoutHex": result.stdout.hex(), "stderr": stderr})
        require(ok, f"{name}: wanted {status}, {diagnostic!r}; got {result.returncode}, {stderr!r}")

    def fixture(model, label, source, route, status=0, diagnostic=None, baseline_status=None):
        name = f"{model}-{label}-{route}"
        image = build(name, source, route)
        case = {"name": name, "model": model, "image": image.name, "imageSha256": sha256(image),
                "expectStatus": status, "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
        if diagnostic:
            case["expectStderrIncludes"] = diagnostic
        check_run(name, interpreter, image, status, diagnostic)
        report["runtimeCases"].append(case)
        if baseline and baseline_status is not None:
            check_run(name + "-baseline", baseline, image, baseline_status,
                      ILLEGAL if baseline_status else None)

    try:
        for model, (word, _) in MODELS.items():
            widths = [size for size in (2, 4, 8) if size >= word]
            for src, dst in product(widths, repeat=2):
                label = f"cuu-{src}-to-{dst}"
                source, oracle = valid_program(model, src, dst)
                report["oracles"][f"{model}-{label}"] = oracle
                for route in ROUTES:
                    fixture(model, label, source, route, baseline_status=1 if 8 in (src, dst) else 0)
            for src, dst, bit in ((4, 8, 63), (8, 4, 0)):
                label = f"wrong-byte-{src}-to-{dst}"
                source, _ = valid_program(model, src, dst, wrong_bit=bit)
                fixture(model, label, source, "plain", 41)
            # 1/12, 3/18, and 9/-2 collide with 2/2, 4/8, and 8/8
            # respectively if width pairs are selected as 10 * src + dst.
            invalid = [(1, 12), (3, 18), (9, -2), (0, 8), (8, 0), (4, 16), (6, 6)]
            if word == 4:
                invalid += [(2, 8), (8, 2), (2, 2)]
            for widths in invalid:
                for route in ROUTES:
                    fixture(model, "invalid-" + "-to-".join(map(str, widths)),
                            invalid_program(model, widths), route, 1, ILLEGAL)
            # Equal-width and widening-round-trip folds must retain the trap
            # if either literal width is outside this model's CUU domain.
            static_invalid = [(16, 16), (4, 16, 4)]
            if word == 4:
                static_invalid += [(2, 2), (2, 4, 2)]
            for widths in static_invalid:
                for route in ROUTES:
                    fixture(model, "invalid-literal-" + "-to-".join(map(str, widths)),
                            invalid_program(model, widths, literal=True), route, 1, ILLEGAL)
        require(all(sha256(Path(path)) == digest for path, digest in fingerprints.items()),
                "tool fingerprint changed during qualification")
        report["status"] = "passed"
    except Exception as error:
        report.update(status="failed", error=str(error))
    finally:
        report["sourceAtEnd"] = source_identity()
        if report["sourceAtEnd"] != report["sourceCheckout"]:
            report.update(status="failed", error="source changed during qualification")
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['status']}: {len(report['checks'])} checks, {len(report['runtimeCases'])} runtime cases")
    if "error" in report:
        print(report["error"], file=sys.stderr)
    return int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
