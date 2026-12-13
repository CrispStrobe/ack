#!/usr/bin/env python3
"""Qualify signed MLI 8, its overflow policy and stack effects with Python integers.

The native images also use the existing public Wasm replay report format.
The compiler/optimizer comes from --staging; --interpreter allows a focused
interpreter component build to be tested against a retained compiler SDK.
"""

import argparse
import itertools
import json
import os
from pathlib import Path
import random
import runpy
import subprocess
import sys

em = runpy.run_path(str(Path(__file__).with_name("em64-values.py")))
MODELS, prefix, finish, raw, sha256 = (em[k] for k in ("MODELS", "prefix", "finish", "raw", "sha256"))
ROUTES = ("plain", "em_opt", "em_opt2")
MINIMUM, MAXIMUM = -(1 << 63), (1 << 63) - 1
ODD, OVERFLOW = "Illegal odd or zero argument", "Integer overflow"


def source_identity():
    metadata = em["source_metadata"](em["ROOT"], excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in metadata.items() if key != "files"}


def vectors():
    boundaries = (MINIMUM, MINIMUM + 1, -(1 << 32), -(1 << 31), -3, -2, -1,
                  0, 1, 2, 3, (1 << 31) - 1, (1 << 32) - 1, (1 << 53) + 1, MAXIMUM)
    result = list(itertools.product(boundaries, repeat=2))
    # Adjacent square-root boundaries distinguish a representable product
    # from the first overflowing positive square without using target division.
    result += [(3037000499, 3037000499), (3037000500, 3037000500),
               (-3037000499, -3037000499), (-3037000500, -3037000500),
               (1 << 62, -2), (-(1 << 62), 2), (-(1 << 62), -2)]
    rng = random.Random(0x4D4C4938)
    result += [(rng.randrange(-(1 << 31), 1 << 31), rng.randrange(-(1 << 31), 1 << 31))
               for _ in range(24)]
    result += [(rng.randrange(MINIMUM, MAXIMUM + 1), rng.randrange(MINIMUM, MAXIMUM + 1))
               for _ in range(24)]
    return result


def guard(model):
    return f" loc 1234\n cmi {MODELS[model][0]}\n zne *1\n"


def compare(label, width=8):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def arithmetic(model, mode, pairs, wrong=False):
    declarations = ["caught\n con 0\nwidth\n con 8\n"]
    body = [" loc 8\n sim\n"] if mode == "masked" else []
    oracle, caught = [], 0
    for index, (left, right) in enumerate(pairs):
        product = left * right
        overflow = not MINIMUM <= product <= MAXIMUM
        answer = product ^ (1 << 63) if wrong else product
        declarations.extend((raw(f"a{index}", left), raw(f"b{index}", right), raw(f"r{index}", answer)))
        oracle.append({"left": str(left), "right": str(right), "product": str(product),
                       "overflow": overflow,
                       "lowBytesHex": (product % (1 << 64)).to_bytes(8, "little").hex()})
        # Both immediate and data-supplied widths execute every vector.
        for instruction in (" mli 8\n", " loe width\n mli\n"):
            body.append(" loc 1234\n")
            if overflow and mode == "checked":
                body.append(f" lpi $handler\n sig\n asp {MODELS[model][1]}\n")
            body.append(f" lae a{index}\n loi 8\n lae b{index}\n loi 8\n" + instruction)
            if overflow and mode == "checked":
                caught += 1
                body.append(f" loe caught\n loc {caught}\n bne *1\n")
            else:
                body.append(compare(f"r{index}"))
            body.append(guard(model))
    # A handled instruction has consumed both operands. RTT resumes without a
    # result, so the sentinel must be immediately below the handler's frame.
    handler = (" pro $handler,0\n lol 0\n loc 3\n bne *2\n ine caught\n rtt\n"
               "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + "".join(declarations) + finish("".join(body), handler), oracle


def transport(model):
    declarations, body = ["scratch\n bss 8,0,0\n"], []
    for index, (left, right) in enumerate(((MINIMUM, 1), (-(1 << 32), -65537), (-((1 << 53) + 1), 3))):
        declarations.extend((raw(f"a{index}", left), raw(f"b{index}", right), raw(f"r{index}", left * right)))
        load = f" loc 1234\n lae a{index}\n loi 8\n lae b{index}\n loi 8\n"
        body.append(load + " mli 8\n lae scratch\n sti 8\n lae scratch\n loi 8\n"
                    + compare(f"r{index}") + guard(model))
        body.append(load + " cal $calculate\n asp 16\n lfr 8\n" + compare(f"r{index}") + guard(model))
    helper = " pro $calculate,0\n lal 8\n loi 8\n lal 0\n loi 8\n mli 8\n ret 8\n end 0\n"
    return prefix(model) + "".join(declarations) + finish("".join(body), helper)


def narrow(model):
    declarations, body = [], []
    for width in ((2, 4) if MODELS[model][0] == 2 else (4,)):
        minimum, maximum = -(1 << (width * 8 - 1)), (1 << (width * 8 - 1)) - 1
        declarations.append(f"width{width}\n con {width}\n")
        for index, (left, right) in enumerate(((13, -7), (-13, -7), (0, minimum), (minimum, 1), (maximum, 1))):
            label = f"v{width}x{index}"
            declarations.extend((raw(label + "a", left, width), raw(label + "b", right, width),
                                 raw(label + "r", left * right, width)))
            for instruction in (f" mli {width}\n", f" loe width{width}\n mli\n"):
                body.append(f" loc 1234\n lae {label}a\n loi {width}\n lae {label}b\n loi {width}\n"
                            + instruction + compare(label + "r", width) + guard(model))
    return prefix(model) + "".join(declarations) + finish("".join(body))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--interpreter", type=Path)
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="prove the predecessor refuses the identical valid wide-product images")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    lib = args.staging.resolve() / "lib/ack"
    interpreter = (args.interpreter or lib / "em_int").resolve()
    baseline = args.baseline_interpreter.resolve() if args.baseline_interpreter else None
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    em["require"](not any(output.iterdir()), "use a fresh evidence directory")
    work = output / "run"
    work.mkdir()
    env = dict(os.environ, TMPDIR=str(work), TMP=str(work))
    tools = [lib / name for name in ("em_encode", "em_opt", "em_opt2", "em_ass")]
    tools += [interpreter] + ([baseline] if baseline else [])
    report = {"schemaVersion": 1, "status": "running", "scope": "MLI8 on EM22/24/44",
              "sourceCheckout": source_identity(), "tools": {str(path): sha256(path) for path in tools},
              "checks": [], "runtimeCases": [], "oracles": {}}

    def run(command):
        return subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=30)

    def execute(name, runner, image, status, diagnostic):
        result = run([runner, "-n1000000", image])
        stderr = result.stderr.decode(errors="replace")
        ok = (result.returncode == status and not result.stdout
              and (diagnostic in stderr if diagnostic else not stderr))
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stdoutHex": result.stdout.hex(), "stderr": stderr})
        em["require"](ok, f"{name}: expected {status}, {diagnostic!r}; got {result.returncode}, {stderr!r}")

    def fixture(model, label, source, status=0, diagnostic=None, *, checked=True, before=False):
        for route in ROUTES:
            name = f"{model}-{label}-{route}"
            text, compact, image = (output / (name + suffix) for suffix in (".e", ".k", ".out"))
            text.write_text(source)
            encoded = run([lib / "em_encode", text, compact])
            em["require"](encoded.returncode == 0, f"{name} encode: {encoded.stderr!r}")
            if route != "plain":
                optimized = run([lib / route, compact])
                em["require"](optimized.returncode == 0, f"{name} optimize: {optimized.stderr!r}")
                compact = output / (name + ".m")
                compact.write_bytes(optimized.stdout)
            assembled = run([lib / "em_ass", "-sx", "-+t" if checked else "--t", "-o", image, compact])
            em["require"](assembled.returncode == 0, f"{name} assemble: {assembled.stderr!r}")
            execute(name, interpreter, image, status, diagnostic)
            case = {"name": name, "model": model, "image": image.name, "imageSha256": sha256(image),
                    "expectStatus": status, "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            report["runtimeCases"].append(case)
            if before and baseline:
                execute(name + "-predecessor", baseline, image, 1, ODD)

    try:
        for model in MODELS:
            for mode in ("checked", "masked", "unchecked"):
                source, oracle = arithmetic(model, mode, vectors())
                report["oracles"][f"{model}-{mode}"] = oracle
                fixture(model, "products-" + mode, source, checked=mode != "unchecked")
            source, _ = arithmetic(model, "checked", [(-7, 13)])
            fixture(model, "new-wide-product", source, before=True)
            source, _ = arithmetic(model, "checked", [(-7, 13)], wrong=True)
            fixture(model, "wrong-high-bit", source, 41)
            fixture(model, "transport", transport(model))
            fixture(model, "narrow-controls", narrow(model))
            for label, left, right in (("minimum-times-minus-one", MINIMUM, -1),
                                       ("maximum-times-two", MAXIMUM, 2)):
                source = prefix(model) + raw("left", left) + raw("right", right)
                fixture(model, label, source + finish(" lae left\n loi 8\n lae right\n loi 8\n mli 8\n asp 8\n"),
                        1, OVERFLOW)
            # Reordering a following NGI ahead of 0 * MIN creates an overflow.
            source = prefix(model) + raw("minimum", MINIMUM) + raw("zero", 0)
            fixture(model, "zero-product-before-negation", source + finish(
                " lae zero\n loi 8\n lae minimum\n loi 8\n mli 8\n ngi 8\n" + compare("zero")))
            # Erasing a multiply by zero must still evaluate an overflowing NGI.
            fixture(model, "negation-before-zero-product", source + finish(
                " lae zero\n loi 8\n lae minimum\n loi 8\n ngi 8\n mli 8\n asp 8\n"), 1, OVERFLOW)
            # The multiply must trap before the still-unsupported DVI width.
            source = prefix(model) + raw("minimum", MINIMUM) + raw("minusone", -1)
            fixture(model, "overflow-before-illegal-division", source + finish(
                " lae minimum\n loi 8\n lae minusone\n loi 8\n mli 8\n zer 8\n dvi 8\n asp 8\n"),
                1, OVERFLOW)
            for width in (0, 1, 6, 16) + ((2,) if MODELS[model][0] == 4 else ()):
                source = prefix(model) + f"width\n con {width}\n"
                fixture(model, f"invalid-dynamic-width-{width}", source + finish(
                    " zer 16\n zer 16\n loe width\n mli\n asp 32\n"), 1, ODD)
            fixture(model, "invalid-immediate-width-16", prefix(model) + finish(
                " zer 16\n zer 16\n mli 16\n asp 16\n"), 1, ODD)
        em["require"](all(sha256(Path(path)) == digest for path, digest in report["tools"].items()),
                      "tool fingerprint changed during qualification")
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
