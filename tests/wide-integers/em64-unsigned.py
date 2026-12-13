#!/usr/bin/env python3
"""Qualify unsigned64 arithmetic and logical shifts against independent Python integers.

ADU/SBU/MLU wrap modulo 2**64. DVU/RMU preserve the existing EIDIVZ trap
and ignored-trap result. SLU/SRU take a word-sized count. Expected bytes
are emitted as U1 data and compared with CMS independently of I8/U8 parsing
and CMI8/CMU8.
The retained runtimeCases can be replayed by scripts/test-wasm-em64.py.
"""

import argparse
import importlib.util
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from brickwright_provenance import BUILD_PRODUCTS, sha256, source_metadata

_spec = importlib.util.spec_from_file_location(
    "em64_values", Path(__file__).with_name("em64-values.py"))
_values = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_values)
MODELS, MASK = _values.MODELS, _values.MASK
prefix, finish, raw, require = _values.prefix, _values.finish, _values.raw, _values.require

OPERATIONS = ("adu", "sbu", "mlu", "dvu", "rmu")
SHIFTS = ("slu", "sru")
ROUTES = ("plain", "em_opt", "em_opt2")
BOUNDARIES = (0, 1, 2, (1 << 16) - 1, 1 << 16, (1 << 31) - 1,
              1 << 31, (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
              (1 << 53) - 1, 1 << 53, (1 << 53) + 1, (1 << 63) - 1,
              1 << 63, (1 << 63) + 1, MASK - 1, MASK)
ODD = "Illegal odd or zero argument"
DIVZERO = "Divide by 0"
FRA_WARNING = "Returned function result may be garbled"


def expected(operation, left, right, width=8):
    modulus = 1 << (8 * width)
    if operation == "adu":
        return (left + right) % modulus
    if operation == "sbu":
        return (left - right) % modulus
    if operation == "mlu":
        return (left * right) % modulus
    if operation == "dvu":
        return left // right
    if operation == "rmu":
        return left % right
    if operation == "slu":
        return (left << right) % modulus
    if operation == "sru":
        return left >> right
    raise ValueError(operation)


def pairs(operation):
    result = list(itertools.product(BOUNDARIES, repeat=2))
    rng = random.Random(0x554E3634)
    result.extend((rng.getrandbits(64), rng.getrandbits(64)) for unused in range(32))
    if operation in ("dvu", "rmu"):
        result = [(left, right) for left, right in result if right]
    return result


def guard_check(model, expected_guard=1234):
    return " loc %d\n cmi %d\n zne *1\n" % (expected_guard, MODELS[model][0])


def byte_check(label, width=8):
    return " lae %s\n loi %d\n cms %d\n zne *1\n" % (label, width, width)


def arithmetic(model, operation, wrong=False):
    declarations, body, oracle = [], [], []
    vectors = [(MASK, MASK)] if wrong else pairs(operation)
    for index, (left, right) in enumerate(vectors):
        answer = expected(operation, left, right)
        tested_answer = answer ^ (1 << 63) if wrong else answer
        a, b, e = ("a%d" % index, "b%d" % index, "e%d" % index)
        declarations.extend((raw(a, left), raw(b, right), raw(e, tested_answer)))
        # A sentinel below both operands verifies the net 16 -> 8 byte effect.
        body.append(" loc 1234\n lae %s\n loi 8\n lae %s\n loi 8\n %s 8\n" %
                    (a, b, operation) + byte_check(e) + guard_check(model))
        oracle.append({"instruction": operation, "left": str(left), "right": str(right),
                       "expected": str(answer), "expectedBytesHex": answer.to_bytes(8, "little").hex(),
                       "deliberatelyWrongHighBit": wrong})
    if not wrong:
        declarations.append("scratch\n bss 8,0,0\n")
        # Selected nontrivial values also cross a store/load and a cal/ret/lfr boundary.
        for index in (2, len(vectors) // 2, len(vectors) - 1):
            a, b, e = ("a%d" % index, "b%d" % index, "e%d" % index)
            load = " loc 1234\n lae %s\n loi 8\n lae %s\n loi 8\n" % (a, b)
            body.append(load + " %s 8\n lae scratch\n sti 8\n lae scratch\n loi 8\n" % operation
                        + byte_check(e) + guard_check(model))
            body.append(load + " cal $calculate\n asp 16\n lfr 8\n"
                        + byte_check(e) + guard_check(model))
    helper = (" pro $calculate,0\n lal 8\n loi 8\n lal 0\n loi 8\n %s 8\n"
              " ret 8\n end 0\n" % operation) if not wrong else ""
    return prefix(model) + "".join(declarations) + finish("".join(body), helper), oracle


def shifts(model, operation, *, wrong=False, oversized=False):
    word = MODELS[model][0]
    declarations, body, oracle = [], [], []
    if oversized:
        # EM leaves these counts undefined. This fixture checks the full
        # interpreter's clamp and its optional checked-image warning.
        vectors = [(0x8000000000000001, count) for count in (64, 65, (1 << (8 * word)) - 1)]
    elif wrong:
        vectors = [(MASK, 1)]
    else:
        values = (0, 1, 1 << 63, MASK, 0x8123456789ABCDEF)
        vectors = itertools.product(values, range(64))

    for i, (value, count) in enumerate(vectors):
        answer = expected(operation, value, min(count, 63))
        # Exercise both immediate and stack-supplied object sizes, with the
        # single-word count sourced from LOC or from independently packed data.
        v, c, e = "v%d" % i, "c%d" % i, "e%d" % i
        declarations.extend((raw(v, value), raw(e, answer ^ (1 << 63) if wrong else answer)))
        count_load = f" loc {count}\n"
        if i % 4 < 2 or oversized:
            declarations.append(raw(c, count, word))
            count_load = f" loe {c}\n"
        instruction = f" loc 8\n {operation}\n" if i % 2 else f" {operation} 8\n"
        body.append(f" loc 1234\n lae {v}\n loi 8\n" + count_load + instruction
                    + byte_check(e) + guard_check(model))
        oracle.append({"instruction": operation, "value": str(value), "count": str(count),
                       "expectedBytesHex": answer.to_bytes(8, "little").hex(),
                       "deliberatelyWrongHighBit": wrong})
    return prefix(model) + "".join(declarations) + finish("".join(body)), oracle


def narrow(model):
    declarations, body, oracle = [], [], []
    widths = (2, 4) if MODELS[model][0] == 2 else (4,)
    for width in widths:
        mask = (1 << (8 * width)) - 1
        for operation in OPERATIONS:
            for left, right in ((0, 1), (mask, 1), (0, mask), (mask, mask),
                                (1 << (8 * width - 1), 3), (12345, 37)):
                answer = expected(operation, left, right, width)
                index = len(oracle)
                a, b, e = ("a%d" % index, "b%d" % index, "e%d" % index)
                declarations.extend((raw(a, left, width), raw(b, right, width), raw(e, answer, width)))
                body.append(" loc 1234\n lae %s\n loi %d\n lae %s\n loi %d\n %s %d\n" %
                            (a, width, b, width, operation, width)
                            + byte_check(e, width) + guard_check(model))
                oracle.append({"instruction": operation, "width": width,
                               "left": str(left), "right": str(right), "expected": str(answer)})
        for operation in SHIFTS:
            left = 0x8123456789ABCDEF & mask
            for right in (0, 1, width * 8 - 1):
                index = len(oracle)
                a, e = "a%d" % index, "e%d" % index
                answer = expected(operation, left, right, width)
                declarations.extend((raw(a, left, width), raw(e, answer, width)))
                body.append(f" loc 1234\n lae {a}\n loi {width}\n loc {right}\n {operation} {width}\n"
                            + byte_check(e, width) + guard_check(model))
                oracle.append({"instruction": operation, "width": width,
                               "left": str(left), "right": str(right), "expected": str(answer)})
    return prefix(model) + "".join(declarations) + finish("".join(body)), oracle


def zero_divisor(model, operation, mode):
    declarations = raw("numerator", MASK) + raw("zero", 0)
    body = " loc 64\n sim\n" if mode != "trap" else ""
    body += " loc 1234\n lae numerator\n loi 8\n lae zero\n loi 8\n %s 8\n" % operation
    body += byte_check("zero") + guard_check(model)
    if mode == "restored":
        # Re-enable EIDIVZ after proving the ignored path actually returned zero.
        body += " loc 0\n sim\n lae numerator\n loi 8\n lae zero\n loi 8\n %s 8\n asp 8\n" % operation
    return prefix(model) + declarations + finish(body)


def handled_zero_divisor(model, operation, *, expected_guard=1234, expected_trap=6):
    pointer = MODELS[model][1]
    declarations = raw("numerator", MASK) + raw("zero", 0) + "caught\n con 0\n"
    declarations += f"initial\n bss {pointer},0,0\n"
    install = f" lpi $handler\n sig\n lae initial\n sti {pointer}\n"
    operands = " loc 1234\n lae numerator\n loi 8\n lae zero\n loi 8\n"
    # The EM reference interpreter pops both operands and takes EIDIVZ before
    # pushing a result. RTT resumes at the next instruction with the guard on top.
    fault = operands + f" {operation} 8\n" + guard_check(model, expected_guard)
    # With the mask set, the same installed handler stays armed and the
    # interpreter yields zero. Clearing the mask must then dispatch the handler.
    masked = operands + f" {operation} 8\n" + byte_check("zero") + guard_check(model)
    body = (install + " loc 64\n sim\n" + masked + " loe caught\n zne *1\n loc 0\n sim\n"
            + fault + " loe caught\n loc 1\n bne *1\n")
    # SIG returns the previous handler. Compare the reset value to the one
    # observed on a fresh interpreter instead of hardcoding a sentinel pointer.
    body += (f" lpi $handler\n sig\n lae initial\n loi {pointer}\n cmp\n zne *1\n"
             + fault + " loe caught\n loc 2\n bne *1\n")
    handler = (f" pro $handler,0\n lol 0\n loc {expected_trap}\n bne *2\n ine caught\n rtt\n"
               "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + declarations + finish(body, handler)


def fra_invalidation(model, operation=None):
    declarations = raw("a", MASK) + raw("b", 3) + raw("returned", 42)
    helper = " pro $return_value,0\n lae returned\n loi 8\n ret 8\n end 0\n"
    if operation:
        declarations += raw("expected", expected(operation, MASK, 3))
        # Put both operands in place before CAL so only the operation under test
        # runs between RET and LFR. The stale function-result value is discarded.
        right = " loc 3\n" if operation in SHIFTS else " lae b\n loi 8\n"
        body = (" loc 1234\n lae a\n loi 8\n" + right + " cal $return_value\n"
                + f" {operation} 8\n lfr 8\n asp 8\n")
        body += byte_check("expected") + guard_check(model)
    else:
        body = " cal $return_value\n lfr 8\n" + byte_check("returned")
    return prefix(model) + declarations + finish(body, helper)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--baseline-staging", type=Path)
    parser.add_argument("--baseline-source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shifts-only", action="store_true",
                        help="qualify logical shifts against a pre-shift baseline with arithmetic already supported")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    require(not (output / "qualification.json").exists(), "use a fresh evidence directory")
    (output / "tmp").mkdir(exist_ok=True)
    env = dict(os.environ, TMPDIR=str(output / "tmp"), TMP=str(output / "tmp"))
    staging = args.staging.resolve()
    baseline = args.baseline_staging.resolve() if args.baseline_staging else None
    tools = {}
    for stage in [staging] + ([baseline] if baseline else []):
        for name in ("em_encode", "em_decode", "em_opt", "em_opt2", "em_ass", "em_int"):
            path = stage / "lib/ack" / name
            require(path.is_file(), "missing tool: " + str(path))
            tools[str(path)] = sha256(path)

    def source_identity(root):
        return {key: value for key, value in source_metadata(
            root, excluded_paths=BUILD_PRODUCTS + ("bdos.img",)).items() if key != "files"}

    report = {"schemaVersion": 1, "status": "running",
              "scope": "unsigned64 " + ("SLU/SRU" if args.shifts_only else "ADU/SBU/MLU/DVU/RMU/SLU/SRU")
                       + "; unchanged EM22/24/44 address models",
              "sourceCheckout": source_identity(ROOT), "tools": tools,
              "checks": [], "commands": [], "fixtures": [], "runtimeCases": [], "oracles": {}}
    if args.baseline_source:
        report["baselineSource"] = source_identity(args.baseline_source.resolve())

    def run(argv, directory=output):
        result = subprocess.run([str(x) for x in argv], cwd=directory, env=env,
                                capture_output=True, timeout=30)
        report["commands"].append({"argv": [str(x) for x in argv], "status": result.returncode,
                                   "stdoutHex": result.stdout.hex(),
                                   "stderr": result.stderr.decode(errors="replace")})
        return result

    def checked(name, condition, **detail):
        report["checks"].append({"name": name, "pass": bool(condition), **detail})
        require(condition, name + ": " + json.dumps(detail))

    def build(name, source, route="plain", stage=staging, *, checked_image=True):
        sourcefile = output / (name + ".e")
        sourcefile.write_text(source)
        compact = output / (name + ".k")
        image = output / (name + ".out")
        result = run([stage / "lib/ack/em_encode", sourcefile, compact])
        require(result.returncode == 0, "encode failed: " + name)
        if route != "plain":
            result = run([stage / ("lib/ack/" + route), compact])
            require(result.returncode == 0, "optimize failed: " + name)
            compact = output / (name + ".m")
            compact.write_bytes(result.stdout)
        result = run([stage / "lib/ack/em_ass", "-sx", "-+t" if checked_image else "--t",
                      "-o", image, compact])
        require(result.returncode == 0 and image.is_file(), "assemble failed: " + name)
        report["fixtures"].append({"name": name, "route": route, "staging": str(stage),
                                   "source": sourcefile.name, "sourceSha256": sha256(sourcefile),
                                   "compact": compact.name, "compactSha256": sha256(compact),
                                   "image": image.name, "imageSha256": sha256(image)})
        return image

    def execute(name, model, image, status=0, diagnostic=None, stage=staging,
                publish=True, fra_warning=None):
        directory = output / ("run-%d" % len(report["commands"]))
        directory.mkdir()
        result = run([stage / "lib/ack/em_int", "-n1000000", image], directory)
        messages = directory / "int.mess"
        message_text = messages.read_text(errors="replace") if messages.is_file() else ""
        ok = (result.returncode == status and not result.stdout and
              (diagnostic in result.stderr.decode(errors="replace") if diagnostic else not result.stderr))
        if fra_warning is not None:
            ok = ok and (FRA_WARNING in message_text) == fra_warning
        checked(name, ok, status=result.returncode, stderr=result.stderr.decode(errors="replace"),
                imageSha256=sha256(image), messages=message_text,
                expectedFraWarning=fra_warning)
        if publish:
            case = {"name": name, "model": model, "image": image.relative_to(output).as_posix(),
                    "imageSha256": sha256(image), "expectStatus": status,
                    "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            report["runtimeCases"].append(case)
        return message_text

    try:
        for model in MODELS:
            source, oracle = narrow(model)
            report["oracles"][model + "-narrow"] = oracle
            for route in ROUTES:
                name = model + "-narrow-" + route
                image = build(name, source, route)
                execute(name, model, image)
                if baseline:
                    old_image = build(name + "-baseline", source, route, baseline)
                    checked(name + " unchanged image", image.read_bytes() == old_image.read_bytes())
                    execute(name + " baseline", model, old_image, stage=baseline, publish=False)
            for operation in SHIFTS:
                source, oracle = shifts(model, operation)
                report["oracles"][model + "-" + operation] = oracle
                for route in ROUTES:
                    name = model + "-" + operation + "8-" + route
                    image = build(name, source, route)
                    execute(name, model, image)
                    if baseline:
                        execute(name + " baseline refusal", model, image, 1, ODD,
                                stage=baseline, publish=False)
                name = model + "-wrong-" + operation
                source, unused = shifts(model, operation, wrong=True)
                execute(name + " high-bit oracle rejected", model, build(name, source), 41)
                source, oracle = shifts(model, operation, oversized=True)
                report["oracles"][model + "-" + operation + "-oversized"] = oracle
                for flag in (False, True):
                    name = model + "-" + operation + ("-checked" if flag else "-unchecked") + "-oversized"
                    image = build(name, source, checked_image=flag)
                    messages = execute(name, model, image, publish=False)
                    checked(name + " warning", ("Shift over too large distance" in messages) == flag)
                name = model + "-fra-" + operation
                image = build(name, fra_invalidation(model, operation))
                execute(name, model, image, publish=False, fra_warning=True)
                name = model + "-unsupported-" + operation + "16"
                code = f" zer 16\n loc 1\n {operation} 16\n asp 16\n"
                execute(name, model, build(name, prefix(model) + finish(code)), 1, ODD)
            # EM44 LDC remains unsupported at runtime. Inspect the compact
            # stream directly so a failed LDC cannot hide an incorrect fold.
            # EM22/24 accept double-word LDC, and must still fold small shifts.
            width = 2 * MODELS[model][0]
            for operation, literal in (("slu", 1), ("sru", 7)):
                counts = (32, 40, 63) if width == 8 else (1,)
                for count in counts:
                    expression = f" ldc {literal}\n loc {count}\n {operation} {width}\n"
                    source = (prefix(model) + " pro $_m_a_i_n,0\n" + expression
                              + f" ret {width}\n end 0\n")
                    folded = "ldc %d" % expected(operation, literal, count, width)
                    wanted = [line.strip() for line in expression.splitlines()] if width == 8 else [folded]
                    for route in ("em_opt", "em_opt2"):
                        name = f"{model}-ldc-{operation}-{count}-{route}"
                        image = build(name, source, route)
                        result = run([staging / "lib/ack/em_decode", image.with_suffix(".m")])
                        decoded = result.stdout.decode().splitlines()
                        actual = [line.strip() for line in decoded
                                  if line.split() and line.split()[0] in ("ldc", "loc", operation)]
                        checked(name + " optimized expression", result.returncode == 0 and actual == wanted,
                                expected=wanted, actual=actual)
            if args.shifts_only:
                continue
            for operation in OPERATIONS:
                source, oracle = arithmetic(model, operation)
                report["oracles"][model + "-" + operation] = oracle
                for route in ROUTES:
                    name = model + "-" + operation + "8-" + route
                    image = build(name, source, route)
                    execute(name, model, image)
                    if baseline:
                        execute(name + " baseline refusal", model, image, 1, ODD,
                                stage=baseline, publish=False)
                source, unused = arithmetic(model, operation, wrong=True)
                name = model + "-wrong-" + operation
                image = build(name, source)
                execute(name + " high-bit oracle rejected", model, image, 41)
                if operation in ("dvu", "rmu"):
                    for mode in ("trap", "ignored", "restored"):
                        for route in ROUTES:
                            name = model + "-" + operation + "-zero-" + mode + "-" + route
                            image = build(name, zero_divisor(model, operation, mode), route)
                            execute(name, model, image, 0 if mode == "ignored" else 1,
                                    None if mode == "ignored" else DIVZERO)
                    for route in ROUTES:
                        name = model + "-" + operation + "-zero-handled-" + route
                        image = build(name, handled_zero_divisor(model, operation), route)
                        execute(name, model, image)
                    # Exercise the guest's two independent failure exits on real images.
                    for label, change, status in (("wrong-trap", {"expected_trap": 7}, 42),
                                                  ("wrong-stack", {"expected_guard": 1235}, 41)):
                        name = model + "-" + operation + "-zero-handled-" + label
                        image = build(name, handled_zero_divisor(model, operation, **change))
                        execute(name, model, image, status)
                name = model + "-fra-" + operation
                image = build(name, fra_invalidation(model, operation))
                execute(name, model, image, publish=False, fra_warning=True)
            name = model + "-fra-positive-control"
            image = build(name, fra_invalidation(model))
            execute(name, model, image, publish=False, fra_warning=False)
            for suffix, code, message in (
                ("adi16", " zer 16\n zer 16\n adi 16\n asp 16\n", ODD),
                ("rmi16", " zer 16\n zer 16\n rmi 16\n asp 16\n", ODD),
                ("cui16", " loc 1\n loc %d\n loc 16\n cui\n asp 16\n" % MODELS[model][0], "Illegal instruction"),
                ("adu16", " zer 16\n zer 16\n adu 16\n asp 16\n", ODD)):
                image = build(model + "-unsupported-" + suffix, prefix(model) + finish(code))
                execute(model + " unsupported " + suffix, model, image, 1, message)
        checked("compiler/runtime fingerprints stable", all(sha256(Path(path)) == digest for path, digest in tools.items()))
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
    finally:
        report["sourceAtEnd"] = source_identity(ROOT)
        if report["sourceAtEnd"] != report["sourceCheckout"]:
            report["status"] = "failed"
            report["error"] = "source changed during qualification"
        (output / "qualification.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("%s: %d checks; %d runtime images; %s" %
          (report["status"], len(report["checks"]), len(report["runtimeCases"]), output))
    if report.get("error"):
        print(report["error"], file=sys.stderr)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
