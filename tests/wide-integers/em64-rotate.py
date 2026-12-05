#!/usr/bin/env python3
"""Execute exact-width EM rotates and replayable negative controls on all three EM models."""

import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

# Reuse the existing suite's EM program convention and source/tool fingerprints.
em = runpy.run_path(str(Path(__file__).with_name("em64-values.py")))
MODELS, raw, require, sha256 = (em[key] for key in ("MODELS", "raw", "require", "sha256"))
ROUTES = ("plain", "em_opt", "em_opt2")
BAD_WIDTH = "Illegal odd or zero argument"


def source_identity():
    metadata = em["source_metadata"](em["ROOT"], excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in metadata.items() if key != "files"}


def expected(operation, value, count, width):
    # Rotate a fixed-length *string* of bits independently of host shifts.
    bits = format(value, f"0{width * 8}b")
    cut = count if operation == "rol" else len(bits) - count
    return int(bits[cut:] + bits[:cut], 2)


def rotation_program(model, operation, width, wrong_bit=None):
    bits = width * 8
    mask = (1 << bits) - 1
    word = MODELS[model][0]
    # Every valid count on a nonperiodic pattern, with explicit wrap,
    # high-bit, zero, and all-ones cases.
    pattern = 0x832194FA17BCEA56 & mask
    vectors = [(pattern, n) for n in range(bits)]
    vectors += [(1, 1), (mask, 1), (0, bits - 1), (1 << (bits - 1), 1), (1, bits - 1)]
    if wrong_bit is not None:
        vectors = [(pattern, 1)]
    declarations = [f"width\n con {width}\n"]
    body, oracle = [], []
    for index, (value, count) in enumerate(vectors):
        answer = expected(operation, value, count, width)
        fixture_answer = answer if wrong_bit is None else answer ^ (1 << wrong_bit)
        declarations.extend((raw(f"a{index}", value, width), raw(f"e{index}", fixture_answer, width),
                             f"n{index}\n con {count}\n"))
        oracle.append({"operandHex": value.to_bytes(width, "little").hex(), "count": count,
                       "expectedHex": answer.to_bytes(width, "little").hex()})
        # A literal width and count exercise peepholes. A variable width and
        # count reach the stack-operand opcode even after optimization.
        for instruction in (f" loc {count}\n {operation} {width}\n",
                            f" loe n{index}\n loe width\n {operation}\n"):
            body.append(f" loc 1234\n lae a{index}\n loi {width}\n" + instruction +
                        f" lae e{index}\n loi {width}\n cms {width}\n zne *1\n"
                        f" loc 1234\n cmi {word}\n zne *1\n")
    source = em["prefix"](model) + "".join(declarations) + em["finish"]("".join(body))
    return source, oracle


def invalid_program(model, operation, width, dynamic):
    # A zero rotation count must still validate its width. In the dynamic
    # case the width and count are separate words on the EM stack.
    instruction = f" loe width\n {operation}\n" if dynamic else f" {operation} {width}\n"
    return (em["prefix"](model) + f"width\n con {width}\n" +
            em["finish"](" zer 16\n loc 0\n" + instruction + " asp 16\n"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="run the same wide images against their predecessor")
    args = parser.parse_args()
    lib = args.staging.resolve() / "lib/ack"
    baseline = args.baseline_interpreter.resolve() if args.baseline_interpreter else None
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    require(not any(output.iterdir()), "use a fresh evidence directory")
    work = output / "run"
    work.mkdir()
    env = dict(os.environ, TMPDIR=str(work), TMP=str(work))
    tools = [lib / name for name in ("em_int", "em_encode", "em_opt", "em_opt2", "em_ass")]
    if baseline:
        tools.append(baseline)
    fingerprints = {str(path): sha256(path) for path in tools}
    report = {"schemaVersion": 1, "status": "running", "sourceCheckout": source_identity(),
              "tools": fingerprints, "checks": [], "runtimeCases": [], "oracles": {}}

    def build(name, source, route):
        source_path, compact, image = (output / (name + suffix) for suffix in (".e", ".k", ".out"))
        source_path.write_text(source)
        subprocess.run([lib / "em_encode", source_path, compact], cwd=work, env=env, timeout=30, check=True)
        if route != "plain":
            optimized = output / (name + ".m")
            with optimized.open("wb") as stream:
                subprocess.run([lib / route, compact], cwd=work, env=env, stdout=stream, timeout=30, check=True)
            compact = optimized
        subprocess.run([lib / "em_ass", "-sx", "-o", image, compact], cwd=work, env=env, timeout=30, check=True)
        return image

    def check(name, runner, image, status, diagnostic):
        result = subprocess.run([runner, "-n1000000", image], cwd=work, env=env,
                                capture_output=True, timeout=30)
        stderr = result.stderr.decode(errors="replace")
        ok = result.returncode == status and not result.stdout and (diagnostic in stderr if diagnostic else not stderr)
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stderr": stderr, "stdoutHex": result.stdout.hex()})
        require(ok, f"{name}: expected exit {status}, {diagnostic!r}; got {result.returncode}, {stderr!r}")

    def fixture(model, label, source, route, status=0, diagnostic=None, baseline_refusal=False):
        name = f"{model}-{label}-{route}"
        image = build(name, source, route)
        check(name, lib / "em_int", image, status, diagnostic)
        case = {"name": name, "model": model, "image": image.name, "imageSha256": sha256(image),
                "expectStatus": status, "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
        if diagnostic:
            case["expectStderrIncludes"] = diagnostic
        report["runtimeCases"].append(case)
        if baseline and baseline_refusal:
            check(name + "-predecessor", baseline, image, 1, BAD_WIDTH)

    try:
        for model, (word, _) in MODELS.items():
            for operation in ("rol", "ror"):
                for width in (2, 4, 8):
                    if width < word:
                        continue
                    label = f"{operation}{width}"
                    source, oracle = rotation_program(model, operation, width)
                    report["oracles"][f"{model}-{label}"] = oracle
                    for route in ROUTES:
                        fixture(model, label, source, route, baseline_refusal=width == 8)
                source, _ = rotation_program(model, operation, 8, wrong_bit=63)
                fixture(model, operation + "-wrong-high-bit", source, "plain", 41)
                # EM44 rejects half-word widths. All three models reject 16
                # bytes and dynamic zero. A literal zero width is unencodable.
                invalid = [(16, False), (16, True), (0, True)]
                if word == 4:
                    invalid.append((2, False))
                for width, dynamic in invalid:
                    label = f"{operation}-invalid-{width}-" + ("stack" if dynamic else "immediate")
                    source = invalid_program(model, operation, width, dynamic)
                    for route in ROUTES:
                        fixture(model, label, source, route, 1, BAD_WIDTH)
        require(all(sha256(Path(path)) == digest for path, digest in fingerprints.items()),
                "tool changed during qualification")
        report["status"] = "passed"
    except Exception as error:
        report.update(status="failed", error=str(error))
    finally:
        report["sourceAtEnd"] = source_identity()
        if report["sourceAtEnd"] != report["sourceCheckout"]:
            report.update(status="failed", error="source changed during qualification")
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['status']}: {len(report['checks'])} checks, {len(report['runtimeCases'])} images")
    if "error" in report:
        print(report["error"], file=sys.stderr)
    return int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
