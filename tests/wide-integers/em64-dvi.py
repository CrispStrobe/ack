#!/usr/bin/env python3
"""Qualify signed DVI 8, its division and overflow policies and stack effects with Python integers.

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
DIVZERO = "Divide by 0"
FRA_WARNING = "Returned function result may be garbled"
unsigned = runpy.run_path(str(Path(__file__).with_name("em64-unsigned.py")))


def source_identity():
    metadata = em["source_metadata"](em["ROOT"], excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in metadata.items() if key != "files"}


def quotient(left, right):
    # Python // floors negative results. Divide absolute values and apply the
    # mathematical sign explicitly for EM's truncation toward zero.
    magnitude = abs(left) // abs(right)
    return -magnitude if (left < 0) != (right < 0) else magnitude


def vectors():
    boundaries = (MINIMUM, MINIMUM + 1, -(1 << 53) - 1, -(1 << 32), -7, -3, -1,
                  0, 1, 3, 7, (1 << 32) + 1, (1 << 53) + 1, MAXIMUM - 1, MAXIMUM)
    result = [(left, right) for left, right in itertools.product(boundaries, repeat=2) if right]
    result += [(MINIMUM, -2), (MINIMUM, 2), (MINIMUM + 1, -2), (MINIMUM + 1, 2),
               (MAXIMUM, -2), (MAXIMUM, 2), (0, MINIMUM)]
    rng = random.Random(0x44564938)
    result += [(rng.randrange(MINIMUM, MAXIMUM + 1), rng.randrange(1, 1 << 31) * sign)
               for sign in (-1, 1) for _ in range(24)]
    result += [(rng.randrange(MINIMUM, MAXIMUM + 1), rng.choice((-1, 1)) * rng.randrange(1, MAXIMUM + 1))
               for _ in range(24)]
    return result


def guard(model):
    return f" loc 1234\n cmi {MODELS[model][0]}\n zne *1\n"


def compare(label, width=8):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def arithmetic(model, mode, pairs, wrong=False, *, expected_guard=1234, expected_trap=3):
    declarations = ["caught\n con 0\nwidth\n con 8\n"]
    body = [" loc 8\n sim\n"] if mode == "masked" else []
    oracle, caught = [], 0
    for index, (left, right) in enumerate(pairs):
        result = quotient(left, right)
        overflow = not MINIMUM <= result <= MAXIMUM
        answer = result ^ (1 << 63) if wrong else result
        declarations.extend((raw(f"a{index}", left), raw(f"b{index}", right), raw(f"r{index}", answer)))
        oracle.append({"left": str(left), "right": str(right), "quotient": str(result),
                       "overflow": overflow,
                       "lowBytesHex": (result % (1 << 64)).to_bytes(8, "little").hex()})
        # Both immediate and data-supplied widths execute every vector.
        for instruction in (" dvi 8\n", " loe width\n dvi\n"):
            body.append(" loc 1234\n")
            if overflow and mode == "checked":
                body.append(f" lpi $handler\n sig\n asp {MODELS[model][1]}\n")
            body.append(f" lae a{index}\n loi 8\n lae b{index}\n loi 8\n" + instruction)
            if overflow and mode == "checked":
                caught += 1
                body.append(f" loe caught\n loc {caught}\n bne *1\n")
            else:
                body.append(compare(f"r{index}"))
            body.append(f" loc {expected_guard}\n cmi {MODELS[model][0]}\n zne *1\n")
    # A handled instruction has consumed both operands. RTT resumes without a
    # result, so the sentinel must be immediately below the handler's frame.
    handler = (f" pro $handler,0\n lol 0\n loc {expected_trap}\n bne *2\n ine caught\n rtt\n"
               "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + "".join(declarations) + finish("".join(body), handler), oracle


def transport(model, operation="dvi"):
    oracle = quotient if operation == "dvi" else remainder
    declarations, body = ["scratch\n bss 8,0,0\n"], []
    for index, (left, right) in enumerate(((MINIMUM, 1), (-(1 << 32), -65537), (-((1 << 53) + 1), 3))):
        declarations.extend((raw(f"a{index}", left), raw(f"b{index}", right), raw(f"r{index}", oracle(left, right))))
        load = f" loc 1234\n lae a{index}\n loi 8\n lae b{index}\n loi 8\n"
        body.append(load + f" {operation} 8\n lae scratch\n sti 8\n lae scratch\n loi 8\n"
                    + compare(f"r{index}") + guard(model))
        body.append(load + " cal $calculate\n asp 16\n lfr 8\n" + compare(f"r{index}") + guard(model))
    helper = f" pro $calculate,0\n lal 8\n loi 8\n lal 0\n loi 8\n {operation} 8\n ret 8\n end 0\n"
    return prefix(model) + "".join(declarations) + finish("".join(body), helper)


def narrow(model, operation="dvi"):
    oracle = quotient if operation == "dvi" else remainder
    declarations, body = [], []
    for width in ((2, 4) if MODELS[model][0] == 2 else (4,)):
        minimum, maximum = -(1 << (width * 8 - 1)), (1 << (width * 8 - 1)) - 1
        declarations.append(f"width{width}\n con {width}\n")
        pairs = ((13, -7), (-13, -7), (-13, 7), (0, minimum), (minimum, 1), (maximum, 1))
        if operation == "rmi":
            pairs += ((minimum, -1), (minimum + 1, -1), (maximum, minimum))
        for index, (left, right) in enumerate(pairs):
            label = f"v{width}x{index}"
            declarations.extend((raw(label + "a", left, width), raw(label + "b", right, width),
                                 raw(label + "r", oracle(left, right), width)))
            for instruction in (f" {operation} {width}\n", f" loe width{width}\n {operation}\n"):
                body.append(f" loc 1234\n lae {label}a\n loi {width}\n lae {label}b\n loi {width}\n"
                            + instruction + compare(label + "r", width) + guard(model))
    return prefix(model) + "".join(declarations) + finish("".join(body))


def dynamic_width(source, operation="dvi"):
    return source.replace(" pro $_m_a_i_n,0\n", "width\n con 8\n pro $_m_a_i_n,0\n").replace(
        f" {operation} 8\n", f" loe width\n {operation}\n")


def remainder(left, right):
    # Independent mathematical oracle, rather than Python's floor-modulo.
    return left - quotient(left, right) * right


def remainder_arithmetic(model, pairs, masked=False, wrong=False):
    declarations = ["width\n con 8\n"]
    body = [" loc 8\n sim\n"] if masked else []
    oracle = []
    for index, (left, right) in enumerate(pairs):
        result = remainder(left, right)
        answer = result ^ (1 << 63) if wrong else result
        declarations.extend((raw(f"a{index}", left), raw(f"b{index}", right), raw(f"r{index}", answer)))
        oracle.append({"left": str(left), "right": str(right), "remainder": str(result),
                       "lowBytesHex": (result % (1 << 64)).to_bytes(8, "little").hex()})
        for instruction in (" rmi 8\n", " loe width\n rmi\n"):
            body.append(f" loc 1234\n lae a{index}\n loi 8\n lae b{index}\n loi 8\n"
                        + instruction + compare(f"r{index}") + guard(model))
    return prefix(model) + "".join(declarations) + finish("".join(body)), oracle


def remainder_fixtures(model, fixture, report):
    for mode in ("checked", "masked", "unchecked"):
        source, oracle = remainder_arithmetic(model, vectors(), masked=mode == "masked")
        report["oracles"][f"{model}-{mode}"] = oracle
        fixture(model, "remainders-" + mode, source, checked=mode != "unchecked")
    source, _ = remainder_arithmetic(model, [(-(1 << 53) - 1, 3)])
    fixture(model, "new-wide-remainder", source, before=True)
    source, _ = remainder_arithmetic(model, [(-7, 13)], wrong=True)
    fixture(model, "wrong-high-bit", source, 41)
    fixture(model, "transport", transport(model, "rmi"))
    fixture(model, "narrow-controls", narrow(model, "rmi"))

    # MIN % -1 is zero, not an integer-overflow trap (unlike DVI).
    source, _ = remainder_arithmetic(model, [(MINIMUM, -1), (MINIMUM, MINIMUM)])
    fixture(model, "minimum-remainder", source)
    source = prefix(model) + raw("minimum", MINIMUM) + raw("zero", 0)
    fixture(model, "zero-remainder-before-negation", source + finish(
        " lae zero\n loi 8\n lae minimum\n loi 8\n rmi 8\n ngi 8\n" + compare("zero")))
    fixture(model, "negation-before-zero-remainder", source + finish(
        " lae zero\n loi 8\n lae minimum\n loi 8\n ngi 8\n rmi 8\n asp 8\n"), 1, OVERFLOW)
    fixture(model, "overflow-before-zero-divisor", source + finish(
        " lae minimum\n loi 8\n ngi 8\n zer 8\n rmi 8\n asp 8\n"), 1, OVERFLOW)
    fixture(model, "zero-divisor-before-negation", source + finish(
        " lae minimum\n loi 8\n zer 8\n rmi 8\n ngi 8\n asp 8\n"), 1, DIVZERO)

    for checked in (True, False):
        for dynamic in (False, True):
            for mode in ("trap", "ignored", "restored"):
                source = unsigned["zero_divisor"](model, "rmi", mode)
                fixture(model, f"zero-{mode}-checked-{checked}-dynamic-{dynamic}",
                        dynamic_width(source, "rmi") if dynamic else source,
                        0 if mode == "ignored" else 1,
                        None if mode == "ignored" else DIVZERO, checked=checked)
            source = unsigned["handled_zero_divisor"](model, "rmi")
            fixture(model, f"zero-handled-checked-{checked}-dynamic-{dynamic}",
                    dynamic_width(source, "rmi") if dynamic else source, checked=checked)
    for label, change, status in (("wrong-trap", {"expected_trap": 7}, 42),
                                  ("wrong-stack", {"expected_guard": 1235}, 41)):
        fixture(model, "zero-handled-" + label,
                unsigned["handled_zero_divisor"](model, "rmi", **change), status)

    word = MODELS[model][0]
    source = prefix(model) + raw("left", -7) + raw("right", 3)
    helper = f" pro $marker,0\n loc 7\n ret {word}\n end 0\n"
    load = " lae left\n loi 8\n lae right\n loi 8\n"
    fixture(model, "fra-remainder", source + finish(
        load + f" cal $marker\n rmi 8\n lfr {word}\n asp {8 + word}\n", helper), fra=True)
    fixture(model, "fra-positive-control", source + finish(
        load + f" rmi 8\n cal $marker\n lfr {word}\n asp {8 + word}\n", helper), fra=False)
    for width in (0, 1, 6, 16) + ((2,) if MODELS[model][0] == 4 else ()):
        source = prefix(model) + f"width\n con {width}\n"
        fixture(model, f"invalid-dynamic-width-{width}", source + finish(
            " zer 16\n zer 16\n loe width\n rmi\n asp 32\n"), 1, ODD)
    fixture(model, "invalid-immediate-width-16", prefix(model) + finish(
        " zer 16\n zer 16\n rmi 16\n asp 16\n"), 1, ODD)


def main(operation="dvi"):
    parser = argparse.ArgumentParser(description=__doc__ if operation == "dvi" else
                                     "Qualify signed RMI 8 using the exact EM integer oracle.")
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--interpreter", type=Path)
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="prove the predecessor refuses the identical valid wide-operation images")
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
    report = {"schemaVersion": 1, "status": "running", "scope": f"{operation.upper()}8 on EM22/24/44",
              "sourceCheckout": source_identity(), "tools": {str(path): sha256(path) for path in tools},
              "checks": [], "runtimeCases": [], "oracles": {}}

    def run(command):
        return subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=30)

    def execute(name, runner, image, status, diagnostic, fra=None):
        messages = work / "int.mess"
        messages.unlink(missing_ok=True)
        result = run([runner, "-n1000000", image])
        stderr = result.stderr.decode(errors="replace")
        observed = messages.read_text(errors="replace") if messages.is_file() else ""
        ok = (result.returncode == status and not result.stdout
              and (diagnostic in stderr if diagnostic else not stderr)
              and (fra is None or (FRA_WARNING in observed) == fra))
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stdoutHex": result.stdout.hex(), "stderr": stderr,
                                 "messages": observed, "expectedFraWarning": fra})
        em["require"](ok, f"{name}: expected {status}, {diagnostic!r}; got {result.returncode}, {stderr!r}")

    def fixture(model, label, source, status=0, diagnostic=None, *, checked=True, before=False, fra=None):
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
            execute(name, interpreter, image, status, diagnostic, fra)
            case = {"name": name, "model": model, "image": image.name, "imageSha256": sha256(image),
                    "expectStatus": status, "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            report["runtimeCases"].append(case)
            if before and baseline:
                execute(name + "-predecessor", baseline, image, 1, ODD)

    try:
        for model in MODELS:
            if operation == "rmi":
                remainder_fixtures(model, fixture, report)
                continue
            for mode in ("checked", "masked", "unchecked"):
                source, oracle = arithmetic(model, mode, vectors())
                report["oracles"][f"{model}-{mode}"] = oracle
                fixture(model, "quotients-" + mode, source, checked=mode != "unchecked")
            source, _ = arithmetic(model, "checked", [(-(1 << 53) - 1, 3)])
            fixture(model, "new-wide-quotient", source, before=True)
            source, _ = arithmetic(model, "checked", [(-7, 13)], wrong=True)
            fixture(model, "wrong-high-bit", source, 41)
            fixture(model, "transport", transport(model))
            fixture(model, "narrow-controls", narrow(model))
            source = prefix(model) + raw("minimum", MINIMUM) + raw("minusone", -1)
            fixture(model, "minimum-divided-by-minus-one", source + finish(
                " lae minimum\n loi 8\n lae minusone\n loi 8\n dvi 8\n asp 8\n"), 1, OVERFLOW)
            # Both failure paths in the returning-overflow handler must be live.
            for label, change, status in (("wrong-trap", {"expected_trap": 7}, 42),
                                          ("wrong-stack", {"expected_guard": 1235}, 41)):
                source, _ = arithmetic(model, "checked", [(MINIMUM, -1)], **change)
                fixture(model, "overflow-handled-" + label, source, status)
            # Dividing zero by MIN is valid. Moving the following NGI ahead of
            # DVI would negate MIN and create an integer overflow.
            source = prefix(model) + raw("minimum", MINIMUM) + raw("zero", 0)
            fixture(model, "zero-quotient-before-negation", source + finish(
                " lae zero\n loi 8\n lae minimum\n loi 8\n dvi 8\n ngi 8\n" + compare("zero")))
            fixture(model, "negation-before-zero-quotient", source + finish(
                " lae zero\n loi 8\n lae minimum\n loi 8\n ngi 8\n dvi 8\n asp 8\n"), 1, OVERFLOW)
            # A zero divisor stays a trap when TEST is disabled. SIM alone
            # masks EIDIVZ; restoring SIM must re-enable the first trap.
            for checked in (True, False):
                for dynamic in (False, True):
                    for mode in ("trap", "ignored", "restored"):
                        source = unsigned["zero_divisor"](model, "dvi", mode)
                        fixture(model, f"zero-{mode}-checked-{checked}-dynamic-{dynamic}",
                                dynamic_width(source) if dynamic else source,
                                0 if mode == "ignored" else 1,
                                None if mode == "ignored" else DIVZERO, checked=checked)
                    source = unsigned["handled_zero_divisor"](model, "dvi")
                    fixture(model, f"zero-handled-checked-{checked}-dynamic-{dynamic}",
                            dynamic_width(source) if dynamic else source, checked=checked)
            for label, change, status in (("wrong-trap", {"expected_trap": 7}, 42),
                                          ("wrong-stack", {"expected_guard": 1235}, 41)):
                fixture(model, "zero-handled-" + label,
                        unsigned["handled_zero_divisor"](model, "dvi", **change), status)
            source = prefix(model) + raw("minimum", MINIMUM) + raw("minusone", -1)
            fixture(model, "overflow-before-division-by-zero", source + finish(
                " lae minimum\n loi 8\n lae minusone\n loi 8\n dvi 8\n zer 8\n dvi 8\n asp 8\n"),
                1, OVERFLOW)
            fixture(model, "division-by-zero-before-negation", source + finish(
                " lae minimum\n loi 8\n zer 8\n dvi 8\n ngi 8\n asp 8\n"), 1, DIVZERO)
            word = MODELS[model][0]
            source = prefix(model) + raw("left", -7) + raw("right", 3)
            helper = f" pro $marker,0\n loc 7\n ret {word}\n end 0\n"
            load = " lae left\n loi 8\n lae right\n loi 8\n"
            fixture(model, "fra-division", source + finish(
                load + f" cal $marker\n dvi 8\n lfr {word}\n asp {8 + word}\n", helper), fra=True)
            fixture(model, "fra-positive-control", source + finish(
                load + f" dvi 8\n cal $marker\n lfr {word}\n asp {8 + word}\n", helper), fra=False)
            for width in (0, 1, 6, 16) + ((2,) if MODELS[model][0] == 4 else ()):
                source = prefix(model) + f"width\n con {width}\n"
                fixture(model, f"invalid-dynamic-width-{width}", source + finish(
                    " zer 16\n zer 16\n loe width\n dvi\n asp 32\n"), 1, ODD)
            fixture(model, "invalid-immediate-width-16", prefix(model) + finish(
                " zer 16\n zer 16\n dvi 16\n asp 16\n"), 1, ODD)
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
