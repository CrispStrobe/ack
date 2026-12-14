#!/usr/bin/env python3
"""Qualify full EM CFI/CFU against exact rational and integer-byte oracles.

IEEE binary32/binary64 operands are decoded as exact fractions. Truncation,
signed range checks and modulo destination bytes never use a host float.
Retained images and explicit runtime contracts drive the public Wasm replay.
"""

import argparse
from fractions import Fraction
from itertools import product
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

em = runpy.run_path(str(Path(__file__).with_name("em64-values.py")))
MODELS, prefix, finish, raw, require, sha256 = (
    em[key] for key in ("MODELS", "prefix", "finish", "raw", "require", "sha256"))
ROUTES = ("plain", "em_opt", "em_opt2")
OPERATIONS = ("cfi", "cfu")
ILLEGAL = "Illegal instruction"
CONVERSION = "Conversion error"
FRA_WARNING = "Returned function result may be garbled"
FLOAT_WARNING = "Local float expected"
FORMATS = {4: (23, 8, 127), 8: (52, 11, 1023)}


def source_identity():
    result = em["source_metadata"](em["ROOT"],
                                   excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in result.items() if key != "files"}


def power_of_two(exponent):
    return Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)


def decode(bits, width):
    """Return the mathematical value, without evaluating floating arithmetic."""
    fraction_bits, exponent_bits, bias = FORMATS[width]
    fraction = bits & ((1 << fraction_bits) - 1)
    exponent = (bits >> fraction_bits) & ((1 << exponent_bits) - 1)
    negative = bool(bits >> (8 * width - 1))
    if exponent == (1 << exponent_bits) - 1:
        return ("nan" if fraction else "infinity"), negative, None
    if not exponent and not fraction:
        return "zero", negative, Fraction(0)
    significand = fraction if not exponent else (1 << fraction_bits) + fraction
    value = significand * power_of_two((exponent or 1) - bias - fraction_bits)
    return ("normal" if exponent else "subnormal"), negative, -value if negative else value


def exact_bits(value, width):
    """Encode only exactly representable fixture inputs; never round one."""
    value = Fraction(value)
    negative, value = value < 0, abs(value)
    fraction_bits, _, bias = FORMATS[width]
    sign = int(negative) << (8 * width - 1)
    if not value:
        return sign
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    if value < power_of_two(exponent):
        exponent -= 1
    quantum = max(exponent, 1 - bias) - fraction_bits
    significand = value / power_of_two(quantum)
    if significand.denominator != 1 or exponent > bias:
        return None
    significand = significand.numerator
    if exponent < 1 - bias:
        bits = significand
    else:
        bits = ((exponent + bias) << fraction_bits) | (significand - (1 << fraction_bits))
    bits |= sign
    require(decode(bits, width)[2] == (-value if negative else value),
            "exact fixture encoding changed its value")
    return bits


def oracle(operation, bits, source_size, dest_size):
    category, negative, value = decode(bits, source_size)
    # Fraction division gives truncation independently of the implementation's
    # representation shifts and bounded machine words.
    truncated = None if value is None else abs(value.numerator) // value.denominator
    if value is not None and value < 0:
        truncated = -truncated
    modulus, sign = 1 << (8 * dest_size), 1 << (8 * dest_size - 1)
    result = 0 if truncated is None else truncated % modulus
    error = operation == "cfi" and (truncated is None or not -sign <= truncated < sign)
    record = {"operation": operation, "sourceSize": source_size, "destSize": dest_size,
              "operandHex": bits.to_bytes(source_size, "little").hex(),
              "category": category, "negative": negative,
              "truncated": None if truncated is None else str(truncated),
              "expectedHex": result.to_bytes(dest_size, "little").hex(),
              "conversionError": error}
    if value is not None:
        record.update(exactNumerator=str(value.numerator), exactDenominator=str(value.denominator))
    return record


def result_bits(record):
    return int.from_bytes(bytes.fromhex(record["expectedHex"]), "little")


def values(width):
    """Both signs of fractional, integer-range and representation boundaries."""
    fraction_bits, exponent_bits, bias = FORMATS[width]
    infinity = ((1 << exponent_bits) - 1) << fraction_bits
    fraction_mask = (1 << fraction_bits) - 1
    candidates = {0, 1, 2, fraction_mask, 1 << fraction_bits,
                  (1 << fraction_bits) + 1, infinity - 1, infinity,
                  infinity | 1, infinity | ((1 << (fraction_bits - 1)) - 1),
                  infinity | (1 << (fraction_bits - 1)),
                  infinity | (1 << (fraction_bits - 1)) | 1,
                  infinity | fraction_mask}
    exponents = [-1, 0, 1, 7, 8, 15, 16, 23, 24, 31, 32, 52, 53,
                 62, 63, 64, 65, 70, 80, 100, 127]
    if width == 8:
        exponents += [128, 200, 1023]
    for exponent, delta in product(exponents, (-1, 0, 1)):
        bits = ((exponent + bias) << fraction_bits) + delta
        if 0 < bits < infinity:
            candidates.add(bits)
    for value in (Fraction(3, 4), Fraction(3, 2), Fraction(7, 4),
                  Fraction(247, 2), Fraction(65533, 2), Fraction(65535, 2),
                  Fraction(65537, 2), Fraction(65539, 2),
                  Fraction(131069, 4), Fraction(131071, 4),
                  Fraction(4294967293, 2), Fraction(4294967295, 2),
                  Fraction(4294967297, 2), Fraction(4294967299, 2)):
        bits = exact_bits(value, width)
        if bits is not None:
            candidates.add(bits)
    if width == 8:
        candidates.update((0x0123456789ABCDEF, 0x43D123456789ABCD,
                           0x43E123456789ABCD, 0x43F123456789ABCD,
                           0x43F0000000000001, 0x7FF000001FFFFFFF))
    else:
        candidates.update((0x4F123456, 0x5F123456, 0x7F800010))
    return sorted(candidates | {bits | (1 << (8 * width - 1)) for bits in candidates})


def check_oracle():
    # Literal IEEE and integer expectations independently anchor the exact
    # rational decoder, including values adjacent to 2^63 and 2^64.
    known = [(0x80000000, 4, 8, 0, False),
             (0x00000001, 4, 2, 0, False),
             (0x80000001, 4, 2, 0, False),
             (0x3FE00000, 4, 2, 1, False),
             (0xBFE00000, 4, 2, -1, False),
             (0xBF400000, 4, 8, 0, False),
             (0x46FFFF00, 4, 2, 32767, False),
             (0xC7000080, 4, 2, -32768, False),
             (0x47000000, 4, 2, 32768, True),
             (0xC7000100, 4, 2, -32769, True),
             (0x41DFFFFFFFE00000, 8, 4, 2147483647, False),
             (0x43DFFFFFFFFFFFFF, 8, 8, (1 << 63) - 1024, False),
             (0x43E0000000000000, 8, 8, 1 << 63, True),
             (0xC3E0000000000000, 8, 8, -(1 << 63), False),
             (0xC3E0000000000001, 8, 8, -(1 << 63) - 2048, True),
             (0x43EFFFFFFFFFFFFF, 8, 8, (1 << 64) - 2048, True),
             (0x43F0000000000000, 8, 8, 0, True),
             (0xC3F0000000000001, 8, 8, -4096, True),
             (0x7F7FFFFF, 4, 8, 0, True),
             (0x7FEFFFFFFFFFFFFF, 8, 8, 0, True),
             (0x7F800000, 4, 8, 0, True),
             (0xFF800000, 4, 4, 0, True),
             (0x7F800001, 4, 4, 0, True),
             (0x7FC00001, 4, 4, 0, True),
             (0x7FF0000000000001, 8, 8, 0, True),
             (0xFFF8000000000001, 8, 8, 0, True)]
    anchors = []
    for operation, (bits, src, dst, answer, signed_error) in product(OPERATIONS, known):
        record = oracle(operation, bits, src, dst)
        expected = (answer % (1 << (8 * dst))).to_bytes(dst, "little").hex()
        require(record["expectedHex"] == expected
                and record["conversionError"] == (operation == "cfi" and signed_error),
                f"independent {operation} oracle anchor failed: {src}->{dst} {bits:x}")
        anchors.append({"operation": operation, "sourceSize": src, "destSize": dst,
                        "operandHex": bits.to_bytes(src, "little").hex(),
                        "expectedHex": expected,
                        "conversionError": operation == "cfi" and signed_error})
    return anchors


def check_bytes(label, width):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def check_guard(model, value=1234):
    return f" loc {value}\n cmi {MODELS[model][0]}\n zne *1\n"


def convert(operation, src, dst, literal=True):
    return ((f" loc {src}\n loc {dst}\n" if literal else
             " loe srcsize\n loe dstsize\n") + f" {operation}\n")


def conversion_program(model, operation, src, dst, mode="checked", *, operands=None,
                       wrong_bit=None, expected_guard=1234, expected_trap=10, install_handler=True):
    pointer = MODELS[model][1]
    declarations = [f"srcsize\n con {src}\ndstsize\n con {dst}\ncaught\n con 0\n"]
    body = [f" lpi $handler\n sig\n asp {pointer}\n"] if install_handler else []
    if mode == "masked":
        body.append(" loc 1024\n sim\n")
    records, caught = [], 0
    for index, bits in enumerate(values(src) if operands is None else operands):
        record = oracle(operation, bits, src, dst)
        records.append(record)
        answer = result_bits(record) ^ ((1 << wrong_bit) if wrong_bit is not None else 0)
        declarations += [raw(f"a{index}", bits, src), raw(f"e{index}", answer, dst)]
        for literal in (False, True):
            trapped = record["conversionError"] and mode == "checked"
            if trapped and install_handler:
                # The handler is consumed on each trap, so reinstall it.
                body.append(f" lpi $handler\n sig\n asp {pointer}\n")
            body.append(f" loc 1234\n lae a{index}\n loi {src}\n"
                        + convert(operation, src, dst, literal))
            if trapped:
                # RTT resumes at the next instruction. There is no result;
                # both width words and the floating source were consumed.
                caught += 1
                body.append(f" loe caught\n loc {caught}\n bne *1\n")
            else:
                body.append(check_bytes(f"e{index}", dst))
            body.append(check_guard(model, expected_guard))
    body.append(f" loe caught\n loc {caught}\n bne *1\n")
    helper = (f" pro $handler,0\n lol 0\n loc {expected_trap}\n bne *2\n"
              " ine caught\n rtt\n2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + "".join(declarations) + finish("".join(body), helper), records


def invalid_program(model, operation, src, dst, *, literal=False, mode="checked", operand=True):
    declarations = "" if literal else f"srcsize\n con {src}\ndstsize\n con {dst}\n"
    body = " loc 1024\n sim\n" if mode == "masked" else ""
    if operand:
        body += " zer 16\n"
    return prefix(model) + declarations + finish(body + convert(operation, src, dst, literal))


def uncaught_program(model, src, dst, bits):
    return prefix(model) + raw("value", bits, src) + finish(
        f" loc 1234\n lae value\n loi {src}\n" + convert("cfi", src, dst))


def transport_program(model, operation, src, dst):
    value = (-1 if operation == "cfi" else 1) * Fraction(247, 2)
    if dst == 8:
        value = -(1 << 63) if operation == "cfi" else (1 << 63) + (2048 if src == 8 else 0)
    bits = exact_bits(value, src)
    require(bits is not None, "transport operand must be exact")
    answer = result_bits(oracle(operation, bits, src, dst))
    declarations = (raw("value", bits, src) + raw("answer", answer, dst)
                    + f"scratch\n bss {dst},0,0\n")
    body = (f" loc 1234\n lae value\n loi {src}\n" + convert(operation, src, dst)
            + f" lae scratch\n sti {dst}\n lae scratch\n loi {dst}\n"
            + f" cal $echo\n asp {dst}\n lfr {dst}\n"
            + check_bytes("answer", dst) + check_guard(model))
    helper = f" pro $echo,0\n lal 0\n loi {dst}\n ret {dst}\n end 0\n"
    return prefix(model) + declarations + finish(body, helper)


def shadow_program(model, operation, src, raw_input=False):
    word = MODELS[model][0]
    bits = 0x3FC00000 if src == 4 else 0x3FF8000000000000
    declarations = raw("value", bits, src) if raw_input else f"value\n rom 1.5F{src}\n"
    declarations += raw("answer", 1, word)
    body = (f" loc 1234\n lae value\n loi {src}\n" + convert(operation, src, word)
            + check_bytes("answer", word) + check_guard(model))
    return prefix(model) + declarations + finish(body)


def fra_program(model, operation=None, src=4, dst=8, overflow=False):
    declarations = raw("returned", 42)
    helper = " pro $return_value,0\n lae returned\n loi 8\n ret 8\n end 0\n"
    if operation is None:
        body = " cal $return_value\n lfr 8\n" + check_bytes("returned", 8)
    else:
        width = src if src in (4, 8) else 4
        bits = (0x7F800000 if width == 4 else 0x7FF0000000000000) if overflow else (
            0x3FC00000 if width == 4 else 0x3FF8000000000000)
        declarations += raw("value", bits, width)
        # All operands predate CAL, isolating the conversion's FRA effect.
        body = (f" loc 1234\n lae value\n loi {width}\n loc {src}\n loc {dst}\n"
                + f" cal $return_value\n {operation}\n")
        if src in (4, 8) and dst in (MODELS[model][0], 4, 8) and not overflow:
            declarations += raw("answer", result_bits(oracle(operation, bits, src, dst)), dst)
            body += " lfr 8\n asp 8\n" + check_bytes("answer", dst) + check_guard(model)
    return prefix(model) + declarations + finish(body, helper)


def mask_restore_program(model, operation, wrong_trap=False):
    word, pointer = MODELS[model]
    dst = word if operation == "cfi" else 8
    bits = exact_bits(1 << (8 * word - 1), 8) if operation == "cfi" else 0xFFF0000000000001
    answer = result_bits(oracle(operation, bits, 8, dst))
    declarations = (raw("value", bits) + raw("answer", answer, dst)
                    + "caught\n con 0\n" + f"initial\n bss {pointer},0,0\n")
    operand = " loc 1234\n lae value\n loi 8\n" + convert(operation, 8, dst)
    body = (f" lpi $handler\n sig\n lae initial\n sti {pointer}\n"
            + " loc 1024\n sim\n" + operand + check_bytes("answer", dst)
            + check_guard(model) + " loe caught\n zne *1\n loc 0\n sim\n" + operand)
    if operation == "cfi":
        body += (check_guard(model) + " loe caught\n loc 1\n bne *1\n"
                 + f" lpi $handler\n sig\n lae initial\n loi {pointer}\n cmp\n zne *1\n"
                 + operand + check_guard(model) + " loe caught\n loc 2\n bne *1\n")
    else:
        body += (check_bytes("answer", dst) + check_guard(model) + " loe caught\n zne *1\n"
                 # CFU has not consumed the installed handler.
                 + " lpi $handler\n sig\n lpi $handler\n cmp\n zne *1\n"
                 + " loc 1234\n loc 10\n trp\n" + check_guard(model)
                 + " loe caught\n loc 1\n bne *1\n"
                 + f" lpi $handler\n sig\n lae initial\n loi {pointer}\n cmp\n zne *1\n")
    helper = (f" pro $handler,0\n lol 0\n loc {3 if wrong_trap else 10}\n bne *2\n"
              " ine caught\n rtt\n2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + declarations + finish(body, helper)


def first_trap_program(model, first):
    word = MODELS[model][0]
    if first == "arithmetic":
        return prefix(model) + raw("minimum", -(1 << 63)) + finish(
            " lae minimum\n loi 8\n ngi 8\n" + convert("cfi", 3, 14))
    if first == "width":
        return prefix(model) + finish(" zer 16\n" + convert("cfi", 3, 14) + " loc 10\n trp\n")
    bits = 0x7FF0000000000000
    body = " loc 1234\n lae value\n loi 8\n"
    if first == "conversion":
        body += convert("cfi", 8, word) + convert("cfu", 3, 14)
    elif first == "cfu-explicit":
        body += convert("cfu", 8, word) + f" asp {word}\n loc 10\n trp\n"
    else:
        body = " loc 1024\n sim\n" + body + convert("cfi", 8, word)
        body += f" asp {word}\n loc 3\n trp\n"
    return prefix(model) + raw("value", bits) + finish(body)


def trap_registers(path):
    """Retain only numeric trap-header fields, never interpreter core bodies."""
    fields = {}
    with path.open("rb") as stream:
        for _ in range(21):
            key, value = stream.readline(128).split(b"=", 1)
            if key in (b"IgnMask", b"SP", b"LB", b"FRA_def", b"FRASize"):
                fields[key.decode("ascii")] = int(value)
    return {"expectIgnoreMask": fields["IgnMask"], "expectFraDefined": bool(fields["FRA_def"]),
            "expectFraSize": fields["FRASize"], "expectStackBytes": fields["LB"] - fields["SP"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--interpreter", type=Path, help="override the staged em_int")
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="retain defined predecessor results, boundary bugs and width refusals")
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
    tools = [lib / name for name in ("em_encode", "em_decode", "em_opt", "em_opt2", "em_ass")]
    tools += [interpreter] + ([baseline] if baseline else [])
    fingerprints = {str(path): sha256(path) for path in tools}
    report = {"schemaVersion": 1, "status": "running",
              "scope": "CFI/CFU, exact truncation, signed range traps and defined modulo/zero results",
              "sourceCheckout": source_identity(), "tools": fingerprints,
              "oracles": {}, "runtimeCases": [], "checks": [], "fixtures": []}

    def command(argv):
        return subprocess.run(argv, cwd=work, env=env, capture_output=True, timeout=30)

    def build(name, source, route, checked):
        text, compact, image = (output / (name + suffix) for suffix in (".e", ".k", ".out"))
        text.write_text(source)
        steps = [([lib / "em_encode", text, compact], None)]
        if route != "plain":
            optimized = output / (name + ".m")
            steps.append(([lib / route, compact], optimized))
            compact = optimized
        steps.append(([lib / "em_ass", "-sx", "-+t" if checked else "--t",
                       "-o", image, compact], None))
        for argv, stdout_file in steps:
            result = command(argv)
            require(result.returncode == 0,
                    f"{name} {argv[0].name}: {result.stderr.decode(errors='replace')}")
            if stdout_file:
                stdout_file.write_bytes(result.stdout)
        report["fixtures"].append({"name": name, "route": route, "checked": checked,
                                   "source": text.name, "sourceSha256": sha256(text),
                                   "compact": compact.name, "compactSha256": sha256(compact),
                                   "image": image.name, "imageSha256": sha256(image)})
        return image

    def check_run(name, runner, image, status, diagnostic, contract):
        core, messages = work / "int.core", work / "int.mess"
        core.unlink(missing_ok=True)
        messages.unlink(missing_ok=True)
        observed = {}
        try:
            result = command([runner, "-n1000000", image])
            if diagnostic:
                observed = trap_registers(core)
        finally:
            core.unlink(missing_ok=True)
        stderr = result.stderr.decode(errors="replace")
        warnings = messages.read_text(errors="replace") if messages.is_file() else ""
        if "expectFraWarning" in contract:
            observed["expectFraWarning"] = FRA_WARNING in warnings
        if "expectFloatWarning" in contract:
            observed["expectFloatWarning"] = FLOAT_WARNING in warnings
        ok = (result.returncode == status and result.stdout == b"" and
              (diagnostic in stderr if diagnostic else not stderr) and
              all(observed[key] == value for key, value in contract.items()))
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stdoutHex": result.stdout.hex(), "stderr": stderr,
                                 "messages": warnings, "observed": observed})
        require(ok, f"{name}: wanted {status}, {diagnostic!r}, {contract}; got "
                    f"{result.returncode}, {stderr!r}, {observed}, messages {warnings!r}")

    def fixture(model, label, source, *, routes=ROUTES, checked=True, status=0,
                diagnostic=None, baseline_expect=None, ignore_mask=0,
                instructions=None, **contract):
        for route in routes:
            name = f"{model}-{label}-{route}"
            image = build(name, source, route, checked)
            if instructions is not None and route != "plain":
                decoded = command([lib / "em_decode", image.with_suffix(".m")])
                ops = [line.split()[0] for line in decoded.stdout.decode().splitlines()
                       if line.split() and line.split()[0] in OPERATIONS]
                require(decoded.returncode == 0 and ops == instructions,
                        f"{name}: expected conversion instructions {instructions}, decoded {ops}")
                report["fixtures"][-1]["conversionInstructions"] = ops
            runtime_contract = dict(contract)
            if diagnostic:
                runtime_contract["expectIgnoreMask"] = ignore_mask
            check_run(name, interpreter, image, status, diagnostic, runtime_contract)
            case = {"name": name, "model": model, "image": image.name,
                    "imageSha256": sha256(image), "expectStatus": status,
                    "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None,
                    "expectIgnoreMask": ignore_mask, **runtime_contract}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            report["runtimeCases"].append(case)
            if baseline and baseline_expect is not None:
                check_run(name + "-baseline", baseline, image, *baseline_expect, {})

    try:
        report["oracleAnchors"] = check_oracle()
        for model, (word, _) in MODELS.items():
            widths = [width for width in (2, 4, 8) if width >= word]
            for operation, src, dst, mode in product(OPERATIONS, (4, 8), widths,
                                                      ("checked", "masked", "unchecked")):
                label = f"{operation}-{src}-to-{dst}-{mode}"
                source, records = conversion_program(model, operation, src, dst, mode)
                report["oracles"][f"{model}-{label}"] = records
                fixture(model, label, source, checked=mode != "unchecked",
                        ignore_mask=1024 if mode == "masked" else 0)

            for operation, src, dst in product(OPERATIONS, (4, 8), widths):
                # All old casts below have a representable host result.
                operands = [exact_bits(value, src) for value in
                            (Fraction(0), Fraction(3, 2), Fraction(247, 2), Fraction(-3, 4))]
                if operation == "cfi":
                    operands += [exact_bits(value, src) for value in (Fraction(-3, 2), Fraction(-247, 2))]
                source, records = conversion_program(model, operation, src, dst,
                                                       operands=operands, install_handler=False)
                report["oracles"][f"{model}-legacy-{operation}-{src}-to-{dst}"] = records
                fixture(model, f"legacy-{operation}-{src}-to-{dst}", source,
                        baseline_expect=(1, ILLEGAL) if dst == 8 else (0, None))
                fixture(model, f"transport-{operation}-{src}-to-{dst}",
                        transport_program(model, operation, src, dst))

            # The predecessor tests the untruncated positive endpoint. Both
            # signs of the fractional neighbor are legal after truncation.
            for src in (4, 8):
                value = Fraction((1 << (8 * word)) - 1, 2)
                bits = exact_bits(value, src)
                if bits is not None:
                    source, records = conversion_program(model, "cfi", src, word,
                                                           operands=[bits], install_handler=False)
                    report["oracles"][f"{model}-pretruncation-{src}"] = records
                    fixture(model, f"pretruncation-{src}", source,
                            baseline_expect=(1, CONVERSION))

            for operation, src, dst, mode, bits, bit in (
                    ("cfi", 8, 8, "checked", 0xC3E0000000000000, 63),
                    ("cfi", 8, word, "masked", 0xC3F0000000000001, 0),
                    ("cfu", 8, 8, "checked", 0x43EFFFFFFFFFFFFF, 0),
                    ("cfu", 4, 8, "checked", 0xBF400000, 0)):
                source, _ = conversion_program(model, operation, src, dst, mode,
                                               operands=[bits], wrong_bit=bit)
                fixture(model, f"wrong-byte-{operation}-{src}-to-{dst}-{bit}", source,
                        status=41, ignore_mask=1024 if mode == "masked" else 0)
            source, _ = conversion_program(model, "cfi", 4, 8,
                                           operands=[0x3FC00000], expected_guard=1235)
            fixture(model, "wrong-stack", source, routes=("plain",), status=41)
            for operation in OPERATIONS:
                fixture(model, f"handler-{operation}", mask_restore_program(model, operation))
                fixture(model, f"wrong-handler-{operation}", mask_restore_program(model, operation, True),
                        routes=("plain",), status=42)

            fixture(model, "fra-control", fra_program(model), expectFraWarning=False)
            for operation, (src, dst) in product(OPERATIONS, ((4, 8), (8, word))):
                fixture(model, f"fra-{operation}-{src}-to-{dst}",
                        fra_program(model, operation, src, dst), expectFraWarning=True)
            for operation in OPERATIONS:
                fixture(model, f"fra-invalid-{operation}", fra_program(model, operation, 3, 14),
                        status=1, diagnostic=ILLEGAL, expectFraDefined=False,
                        expectFraSize=8, expectStackBytes=4 + word)
            fixture(model, "fra-conversion", fra_program(model, "cfi", 8, 8, True),
                    status=1, diagnostic=CONVERSION, expectFraDefined=False,
                    expectFraSize=8, expectStackBytes=word)
            for operation, src, raw_input in product(OPERATIONS, (4, 8), (False, True)):
                fixture(model, f"shadow-{operation}-{src}-raw-{raw_input}",
                        shadow_program(model, operation, src, raw_input),
                        expectFloatWarning=raw_input)

            # Uncaught conversions check the consumed-source stack state,
            # independently of the returning-handler byte comparisons.
            for dst in sorted({word, 8}):
                positive = exact_bits(1 << (8 * dst - 1), 8)
                negative = exact_bits(-(1 << (8 * dst - 1)), 8) + 1
                for label, bits in (("upper", positive), ("lower", negative),
                                    ("infinity", 0x7FF0000000000000),
                                    ("signalling-nan", 0xFFF0000000000001)):
                    # The next representable number below the negative
                    # endpoint can still truncate in range for narrow ints.
                    if not oracle("cfi", bits, 8, dst)["conversionError"]:
                        bits = exact_bits(-(1 << (8 * dst - 1)) - 1, 8)
                    fixture(model, f"uncaught-{dst}-{label}", uncaught_program(model, 8, dst, bits),
                            status=1, diagnostic=CONVERSION, expectStackBytes=word,
                            instructions=["cfi"])
            for first, diagnostic, mask in (("arithmetic", "Integer overflow", 0),
                                             ("width", ILLEGAL, 0),
                                             ("conversion", CONVERSION, 0),
                                             ("cfu-explicit", CONVERSION, 0),
                                             ("masked-explicit", "Integer overflow", 1024)):
                extra = {"expectStackBytes": 16 if first == "width" else word}
                if first == "arithmetic":
                    extra = {}
                fixture(model, "first-" + first, first_trap_program(model, first),
                        status=1, diagnostic=diagnostic, ignore_mask=mask, **extra)

            sign = 1 << (8 * word - 1)
            invalid = [(3, 14), (7, 14), (0, 44), (-1, 54),
                       (0, 4), (4, 0), (1, 4), (4, 1), (2, 4),
                       (4, 16), (16, 4), (8, 16), (4, -1),
                       (-sign, -sign), (sign - 1, sign - 1)]
            if word == 4:
                invalid += [(4, 2), (8, 2)]
            for operation in OPERATIONS:
                for src, dst in invalid:
                    fixture(model, f"invalid-{operation}-{src}-to-{dst}",
                            invalid_program(model, operation, src, dst),
                            status=1, diagnostic=ILLEGAL, expectStackBytes=16,
                            baseline_expect=(0, None) if (src, dst) == (3, 14) else None)
                for (src, dst), mode in product(((3, 14), (4, 16)), ("masked", "unchecked")):
                    fixture(model, f"invalid-{operation}-{src}-to-{dst}-{mode}",
                            invalid_program(model, operation, src, dst, literal=True, mode=mode),
                            checked=mode != "unchecked", status=1, diagnostic=ILLEGAL,
                            ignore_mask=1024 if mode == "masked" else 0, expectStackBytes=16,
                            instructions=[operation])
                fixture(model, f"invalid-before-operand-{operation}",
                        invalid_program(model, operation, 3, 14, literal=True, operand=False),
                        status=1, diagnostic=ILLEGAL, expectStackBytes=0,
                        instructions=[operation])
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
