#!/usr/bin/env python3
"""Qualify full EM CFF against exact rational and IEEE representation oracles.

Compare guest binary32 and binary64 results as raw bytes. No host float
participates in the expected values. Exact fractions select finite results;
representation rules specify signed zeros and NaN sign/payload quieting.
Retained images and runtime contracts also drive the public Wasm replay.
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
    fraction_bits, exponent_bits, bias = FORMATS[width]
    fraction = bits & ((1 << fraction_bits) - 1)
    exponent = (bits >> fraction_bits) & ((1 << exponent_bits) - 1)
    negative = bool(bits >> (8 * width - 1))
    if exponent == (1 << exponent_bits) - 1:
        return ("nan" if fraction else "infinity"), negative, fraction, None
    if not exponent and not fraction:
        return "zero", negative, fraction, Fraction(0)
    significand = fraction if not exponent else (1 << fraction_bits) + fraction
    value = significand * power_of_two((exponent or 1) - bias - fraction_bits)
    return "subnormal" if not exponent else "normal", negative, fraction, value


def encode_finite(value, width):
    """Round an exact fraction to its nearest destination grid point."""
    fraction_bits, exponent_bits, bias = FORMATS[width]
    if not value:
        return 0, {"quantumPower": 1 - bias - fraction_bits,
                   "roundedSignificand": "0", "tie": False}
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    if value < power_of_two(exponent):
        exponent -= 1
    quantum = max(exponent, 1 - bias) - fraction_bits
    scaled = value / power_of_two(quantum)
    significand, remainder = divmod(scaled.numerator, scaled.denominator)
    twice = remainder * 2
    tie = twice == scaled.denominator
    if twice > scaled.denominator or (tie and significand % 2):
        significand += 1
    detail = {"quantumPower": quantum, "roundedSignificand": str(significand), "tie": tie}
    if exponent < 1 - bias:
        # Encodings run continuously from zero through the first normal.
        return significand, detail
    if significand == 1 << (fraction_bits + 1):
        significand >>= 1
        exponent += 1
    if exponent > bias:
        return ((1 << exponent_bits) - 1) << fraction_bits, detail
    return ((exponent + bias) << fraction_bits) | (significand - (1 << fraction_bits)), detail


def oracle(bits, source_size, dest_size):
    category, negative, fraction, value = decode(bits, source_size)
    source_fraction_bits = FORMATS[source_size][0]
    dest_fraction_bits, dest_exponent_bits, _ = FORMATS[dest_size]
    detail = {}
    if source_size == dest_size:
        answer = bits
    else:
        sign = int(negative) << (8 * dest_size - 1)
        if category in ("nan", "infinity"):
            answer = ((1 << dest_exponent_bits) - 1) << dest_fraction_bits
            if category == "nan":
                shift = dest_fraction_bits - source_fraction_bits
                answer |= fraction << shift if shift >= 0 else fraction >> -shift
                answer |= 1 << (dest_fraction_bits - 1)
        else:
            answer, detail = encode_finite(value, dest_size)
        answer |= sign
    record = {"sourceSize": source_size, "destSize": dest_size,
              "operandHex": bits.to_bytes(source_size, "little").hex(),
              "category": category, "negative": negative,
              "expectedHex": answer.to_bytes(dest_size, "little").hex(), **detail}
    if value is not None:
        record.update(exactNumerator=str(-value.numerator if negative else value.numerator),
                      exactDenominator=str(value.denominator))
    return record


def result_bits(record):
    return int.from_bytes(bytes.fromhex(record["expectedHex"]), "little")


def exact_binary64(value):
    bits, _ = encode_finite(value, 8)
    require(decode(bits, 8)[3] == value, "fixture midpoint is not exact binary64")
    return bits


def values(width):
    """Both signs of format boundaries, payloads and binary32 rounding ties."""
    fraction_bits, exponent_bits, bias = FORMATS[width]
    fraction_mask = (1 << fraction_bits) - 1
    infinity = ((1 << exponent_bits) - 1) << fraction_bits
    candidates = {0, 1, 2, 3, fraction_mask - 1, fraction_mask,
                  1 << fraction_bits, (1 << fraction_bits) + 1,
                  infinity - 2, infinity - 1, infinity,
                  infinity | 1, infinity | ((1 << (fraction_bits - 1)) - 1),
                  infinity | (1 << (fraction_bits - 1)),
                  infinity | (1 << (fraction_bits - 1)) | 1,
                  infinity | (1 << (fraction_bits - 1)) | 0x12345,
                  infinity | fraction_mask}
    exponents = ((-126, -125, -100, -1, 0, 1, 24, 53, 62, 63, 100, 126, 127)
                 if width == 4 else
                 (-1022, -151, -150, -149, -148, -127, -126, -125, -24,
                  -1, 0, 1, 24, 53, 100, 127, 128, 1023))
    for exponent, delta in product(exponents, (-1, 0, 1)):
        bits = ((exponent + bias) << fraction_bits) + delta
        if 0 <= bits < infinity:
            candidates.add(bits)
    if width == 8:
        # All midpoints and neighboring binary64 representations are exact.
        midpoints = [power_of_two(-150), 3 * power_of_two(-150),
                     5 * power_of_two(-150),
                     power_of_two(-126) - power_of_two(-150),
                     power_of_two(-126) + power_of_two(-150),
                     power_of_two(128) - power_of_two(103)]
        for exponent in (-125, -1, 0, 1, 24, 63, 127):
            midpoints += [power_of_two(exponent) + power_of_two(exponent - 24),
                          power_of_two(exponent) + 3 * power_of_two(exponent - 24),
                          power_of_two(exponent + 1) - power_of_two(exponent - 24)]
        for midpoint in midpoints:
            bits = exact_binary64(midpoint)
            candidates.update((bits - 1, bits, bits + 1))
        candidates.update((0x0123456789ABCDEF, 0x3FF199999999999A,
                           0x400921FB54442D18, 0x7FF0000000000010,
                           0x7FF000001FFFFFFF, 0x7FF0000020000000))
    return sorted(candidates | {value | (1 << (8 * width - 1)) for value in candidates})


def check_oracle():
    # Literal IEEE bit expectations anchor identity, tie parity, underflow,
    # overflow and the NaN policy independently of the rational encoder.
    known = [(0x80000000, 4, 8, 0x8000000000000000),
             (0x00000001, 4, 8, 0x36A0000000000000),
             (0x007FFFFF, 4, 8, 0x380FFFFFC0000000),
             (0x7F7FFFFF, 4, 8, 0x47EFFFFFE0000000),
             (0x7F800001, 4, 8, 0x7FF8000020000000),
             (0xFF800001, 4, 8, 0xFFF8000020000000),
             (0x7F800001, 4, 4, 0x7F800001),
             (0x7FF0000000000001, 8, 8, 0x7FF0000000000001),
             (0x3FF0000010000000, 8, 4, 0x3F800000),
             (0x3FF0000010000001, 8, 4, 0x3F800001),
             (0x3FF0000030000000, 8, 4, 0x3F800002),
             (0x3690000000000000, 8, 4, 0x00000000),
             (0x3690000000000001, 8, 4, 0x00000001),
             (0xB690000000000000, 8, 4, 0x80000000),
             (0x36A8000000000000, 8, 4, 0x00000002),
             (0x380FFFFFE0000000, 8, 4, 0x00800000),
             (0x47EFFFFFEFFFFFFF, 8, 4, 0x7F7FFFFF),
             (0x47EFFFFFF0000000, 8, 4, 0x7F800000),
             (0xC7EFFFFFF0000000, 8, 4, 0xFF800000),
             (0x7FF0000000000001, 8, 4, 0x7FC00000),
             (0xFFF0000020000000, 8, 4, 0xFFC00001),
             (0x7FF8000000000000, 8, 4, 0x7FC00000)]
    for bits, src, dst, answer in known:
        require(result_bits(oracle(bits, src, dst)) == answer,
                f"independent CFF oracle anchor failed: {src}->{dst} {bits:x}")
    return [{"sourceSize": src, "destSize": dst,
             "operandHex": bits.to_bytes(src, "little").hex(),
             "expectedHex": answer.to_bytes(dst, "little").hex()}
            for bits, src, dst, answer in known]


def check_bytes(label, width):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def check_guard(model, value=1234):
    return f" loc {value}\n cmi {MODELS[model][0]}\n zne *1\n"


def convert(src, dst, literal=True):
    return ((f" loc {src}\n loc {dst}\n" if literal else
             " loe srcsize\n loe dstsize\n") + " cff\n")


def conversion_program(model, src, dst, mode="checked", *, operands=None,
                       wrong_bit=None, guard=1234):
    declarations = [f"srcsize\n con {src}\ndstsize\n con {dst}\n"]
    body = [" loc 1024\n sim\n"] if mode == "masked" else []
    records = []
    for index, bits in enumerate(values(src) if operands is None else operands):
        record = oracle(bits, src, dst)
        records.append(record)
        answer = result_bits(record) ^ ((1 << wrong_bit) if wrong_bit is not None else 0)
        declarations += [raw(f"a{index}", bits, src), raw(f"e{index}", answer, dst)]
        for literal in (False, True):
            body.append(f" loc 1234\n lae a{index}\n loi {src}\n"
                        + convert(src, dst, literal) + check_bytes(f"e{index}", dst)
                        + check_guard(model, guard))
    return prefix(model) + "".join(declarations) + finish("".join(body)), records


def invalid_program(model, src, dst, *, literal=False, mode="checked", operand=True):
    body = " loc 1024\n sim\n" if mode == "masked" else ""
    if operand:
        body += " zer 16\n"
    declarations = "" if literal else f"srcsize\n con {src}\ndstsize\n con {dst}\n"
    return prefix(model) + declarations + finish(body + convert(src, dst, literal))


def peephole_program(model, kind, value=0x3F800000):
    if kind == "invalid-equal":
        return prefix(model) + finish(" zer 16\n" + convert(2, 2))
    if kind == "invalid-roundtrip":
        return prefix(model) + finish(" zer 16\n" + convert(4, 16) + convert(16, 4))
    if kind == "alias":
        return prefix(model) + finish(" zer 16\n" + convert(3, 14))
    width = 8 if kind in ("identity-8", "narrow-roundtrip") else 4
    conversions = ([(width, width)] if kind.startswith("identity") else
                   [(width, 12 - width), (12 - width, width)])
    answer = value
    for src, dst in conversions:
        answer = result_bits(oracle(answer, src, dst))
    declarations = raw("value", value, width) + raw("answer", answer, width)
    body = f" loc 1234\n lae value\n loi {width}\n"
    body += "".join(convert(src, dst) for src, dst in conversions)
    return prefix(model) + declarations + finish(body + check_bytes("answer", width) + check_guard(model))


def transport_program(model, src, dst):
    bits = 0xFF800001 if src == 4 else 0xBFF0000010000001
    answer = result_bits(oracle(bits, src, dst))
    declarations = (raw("value", bits, src) + raw("answer", answer, dst)
                    + f"scratch\n bss {dst},0,0\n")
    body = (f" loc 1234\n lae value\n loi {src}\n" + convert(src, dst)
            + f" lae scratch\n sti {dst}\n lae scratch\n loi {dst}\n"
            + f" cal $echo\n asp {dst}\n lfr {dst}\n"
            + check_bytes("answer", dst) + check_guard(model))
    helper = f" pro $echo,0\n lal 0\n loi {dst}\n ret {dst}\n end 0\n"
    return prefix(model) + declarations + finish(body, helper)


def shadow_program(model, src, raw_input=False):
    """Store/reload and a second FP read must retain the result's SH_FLOAT."""
    dst = 12 - src
    bits = 0x3FC00000 if src == 4 else 0x3FF8000000000000
    declarations = raw("value", bits, src) if raw_input else f"value\n rom 1.5F{src}\n"
    declarations += f"answer\n rom 1.5F{src}\nscratch\n bss {dst},0,0\n"
    body = (f" loc 1234\n lae value\n loi {src}\n" + convert(src, dst)
            + f" lae scratch\n sti {dst}\n lae scratch\n loi {dst}\n"
            + convert(dst, src) + f" lae answer\n loi {src}\n cmf {src}\n zne *1\n"
            + check_guard(model))
    return prefix(model) + declarations + finish(body)


def handler_program(model, wrong_trap=False):
    pointer = MODELS[model][1]
    declarations, operands = ["caught\n con 0\n"], []
    for index, (bits, src, dst) in enumerate(((0x7F800001, 4, 8),
                                            (0x47EFFFFFF0000000, 8, 4),
                                            (0xB690000000000000, 8, 4))):
        declarations += [raw(f"value{index}", bits, src),
                         raw(f"answer{index}", result_bits(oracle(bits, src, dst)), dst)]
        operands.append(f" loc 1234\n lae value{index}\n loi {src}\n" + convert(src, dst)
                        + check_bytes(f"answer{index}", dst) + check_guard(model))
    operand = "".join(operands)
    body = (f" lpi $handler\n sig\n asp {pointer}\n loc 1024\n sim\n" + operand
            + " loc 10\n trp\n loe caught\n zne *1\n loc 0\n sim\n" + operand
            + " loe caught\n zne *1\n loc 1234\n loc 10\n trp\n"
            + check_guard(model) + " loe caught\n loc 1\n bne *1\n")
    helper = (f" pro $handler,0\n lol 0\n loc {3 if wrong_trap else 10}\n bne *2\n"
              " ine caught\n rtt\n2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + "".join(declarations) + finish(body, helper)


def fra_program(model, src=None, dst=None):
    declarations = raw("returned", 42)
    helper = " pro $return_value,0\n lae returned\n loi 8\n ret 8\n end 0\n"
    if src is None:
        body = " cal $return_value\n lfr 8\n" + check_bytes("returned", 8)
    else:
        width = src if src in (4, 8) else 4
        bits = 0x80000000 if width == 4 else 0x3FF0000010000001
        declarations += raw("value", bits, width)
        # Widths and operand predate CAL: CFF alone invalidates the FRA.
        body = f" lae value\n loi {width}\n loc {src}\n loc {dst}\n cal $return_value\n cff\n"
        if src in (4, 8) and dst in (4, 8):
            declarations += raw("answer", result_bits(oracle(bits, src, dst)), dst)
            body += " lfr 8\n asp 8\n" + check_bytes("answer", dst)
    return prefix(model) + declarations + finish(body, helper)


def first_trap_program(model, first):
    if first == "arithmetic":
        return prefix(model) + raw("minimum", -(1 << 63)) + finish(
            " lae minimum\n loi 8\n ngi 8\n" + convert(3, 14))
    if first == "explicit":
        return prefix(model) + raw("value", 0x47EFFFFFF0000000) + finish(
            " lae value\n loi 8\n" + convert(8, 4) + " asp 4\n loc 10\n trp\n")
    return prefix(model) + finish(" zer 16\n" + convert(3, 14) + " loc 10\n trp\n")


def trap_registers(path):
    """Read required numeric registers only; core payloads are never retained."""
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
                        help="check predecessor finite results and invalid-width acceptance")
    parser.add_argument("--baseline-staging", type=Path,
                        help="old SDK: isolate both old optimizer defects using the current interpreter")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    lib = args.staging.resolve() / "lib/ack"
    interpreter = (args.interpreter or lib / "em_int").resolve()
    baseline_lib = args.baseline_staging.resolve() / "lib/ack" if args.baseline_staging else None
    baseline = (args.baseline_interpreter.resolve() if args.baseline_interpreter else
                baseline_lib / "em_int" if baseline_lib else None)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    require(not any(output.iterdir()), "use a fresh evidence directory")
    work = output / "run"
    work.mkdir()
    env = dict(os.environ, TMPDIR=str(work), TMP=str(work))
    tools = [lib / name for name in ("em_encode", "em_decode", "em_opt", "em_opt2", "em_ass")]
    tools += [interpreter] + ([baseline] if baseline else [])
    if baseline_lib:
        tools += [baseline_lib / name for name in ROUTES[1:]]
    fingerprints = {str(path): sha256(path) for path in tools}
    report = {"schemaVersion": 1, "status": "running",
              "scope": "CFF, IEEE binary32/binary64 widths and representation semantics",
              "sourceCheckout": source_identity(), "tools": fingerprints,
              "oracles": {}, "runtimeCases": [], "checks": [], "fixtures": []}

    def command(argv):
        return subprocess.run(argv, cwd=work, env=env, capture_output=True, timeout=30)

    def build(name, source, route, checked, old_optimizer=False):
        text, compact, image = (output / (name + suffix) for suffix in (".e", ".k", ".out"))
        text.write_text(source)
        steps = [([lib / "em_encode", text, compact], None)]
        if route != "plain":
            optimized = output / (name + ".m")
            steps.append(([(baseline_lib if old_optimizer else lib) / route, compact], optimized))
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
                                   "oldOptimizer": old_optimizer,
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

    def check_instructions(image, count):
        decoded = command([lib / "em_decode", image.with_suffix(".m")])
        ops = [line.split() for line in decoded.stdout.decode().splitlines()
               if line.split() and line.split()[0] == "cff"]
        require(decoded.returncode == 0 and len(ops) == count,
                f"{image.stem}: expected {count} CFF instructions, decoded {ops}")
        report["fixtures"][-1]["conversionInstructions"] = ops

    def fixture(model, label, source, *, routes=ROUTES, checked=True, status=0,
                diagnostic=None, baseline_expect=None, ignore_mask=0,
                instructions=None, old_optimizer_expect=None, **contract):
        for route in routes:
            name = f"{model}-{label}-{route}"
            image = build(name, source, route, checked)
            if instructions is not None and route != "plain":
                check_instructions(image, instructions)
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
            if baseline_lib and route != "plain" and old_optimizer_expect is not None:
                old_image = build(name + "-old-optimizer", source, route, checked, True)
                old_status, old_diagnostic, old_count = old_optimizer_expect
                check_instructions(old_image, old_count)
                check_run(old_image.stem, interpreter, old_image, old_status, old_diagnostic, {})

    try:
        report["oracleAnchors"] = check_oracle()
        for model, (word, _) in MODELS.items():
            for src, dst, mode in product((4, 8), (4, 8), ("checked", "masked", "unchecked")):
                label = f"cff-{src}-to-{dst}-{mode}"
                source, records = conversion_program(model, src, dst, mode)
                report["oracles"][f"{model}-{label}"] = records
                fixture(model, label, source, checked=mode != "unchecked",
                        ignore_mask=1024 if mode == "masked" else 0)

            for src, dst in product((4, 8), repeat=2):
                # Compare predecessor casts only for finite in-range values.
                operands = ([0, 0x80000000, 0x3F800000, 0xBF800000, 0x41200000]
                            if src == 4 else
                            [0, 0x8000000000000000, 0x3FF0000000000000,
                             0xBFF0000000000000, 0x4024000000000000])
                source, records = conversion_program(model, src, dst, operands=operands)
                report["oracles"][f"{model}-legacy-{src}-to-{dst}"] = records
                fixture(model, f"legacy-{src}-to-{dst}", source, baseline_expect=(0, None))
                fixture(model, f"call-store-{src}-to-{dst}", transport_program(model, src, dst))
                fixture(model, f"fra-{src}-to-{dst}", fra_program(model, src, dst),
                        expectFraWarning=True)

            for src, dst, bits, bit in ((4, 4, 0x7F800001, 22),
                                        (4, 8, 0x80000000, 63),
                                        (8, 4, 0x3FF0000010000001, 0),
                                        (8, 4, 0x7FF0000000000001, 22),
                                        (8, 8, 0x7FF0000000000001, 51)):
                source, _ = conversion_program(model, src, dst, operands=[bits], wrong_bit=bit)
                fixture(model, f"wrong-byte-{src}-to-{dst}-{bit}", source, status=41)
            source, _ = conversion_program(model, 8, 4, operands=[0x3FF0000000000000], guard=1235)
            fixture(model, "wrong-stack", source, routes=("plain",), status=41)
            fixture(model, "handler", handler_program(model))
            fixture(model, "wrong-handler", handler_program(model, True), routes=("plain",), status=42)
            fixture(model, "fra-control", fra_program(model), expectFraWarning=False)
            for src, raw_input in product((4, 8), (False, True)):
                fixture(model, f"shadow-{src}-raw-{raw_input}", shadow_program(model, src, raw_input),
                        expectFloatWarning=raw_input)
            for src, dst in ((2, 2), (3, 14), (4, 16), (8, 2)):
                fixture(model, f"fra-invalid-{src}-to-{dst}", fra_program(model, src, dst),
                        status=1, diagnostic=ILLEGAL, expectFraDefined=False,
                        expectFraSize=8, expectStackBytes=src if src in (4, 8) else 4)
            for first, diagnostic in (("arithmetic", "Integer overflow"),
                                      ("explicit", CONVERSION), ("width", ILLEGAL)):
                fixture(model, f"first-{first}", first_trap_program(model, first),
                        status=1, diagnostic=diagnostic)

            for kind, bits in (("identity-4", 0x3F800000),
                               ("identity-4", 0x7F800001),
                               ("identity-8", 0x7FF0000000000001),
                               ("roundtrip", 0x3F800000), ("roundtrip", 0x80000000),
                               ("roundtrip", 0x7FC00001), ("roundtrip", 0x7F800001),
                               ("narrow-roundtrip", 0x3FF0000010000001)):
                identity = kind.startswith("identity")
                old_count = 2 if kind == "narrow-roundtrip" else 0
                old_status = 41 if kind == "roundtrip" and bits == 0x7F800001 else 0
                fixture(model, f"peephole-{kind}-{bits:x}", peephole_program(model, kind, bits),
                        instructions=0 if identity else 2,
                        old_optimizer_expect=(old_status, None, old_count))
            for kind, count, old_count in (("invalid-equal", 1, 0),
                                          ("invalid-roundtrip", 2, 0), ("alias", 1, 1)):
                fixture(model, "peephole-" + kind, peephole_program(model, kind),
                        status=1, diagnostic=ILLEGAL, expectStackBytes=16, instructions=count,
                        baseline_expect=(0, None) if kind == "alias" else None,
                        old_optimizer_expect=(1, ILLEGAL, old_count) if kind == "alias"
                        else (0, None, old_count))

            sign = 1 << (8 * word - 1)
            invalid = [(3, 14), (3, 18), (0, 44), (-1, 54), (7, 14), (7, 18),
                       (0, 8), (8, 0), (0, 0), (1, 4), (4, 1), (2, 4), (4, 2),
                       (2, 2), (4, 16), (16, 4), (8, 16), (16, 8), (16, 16),
                       (6, 4), (4, 6), (-1, 8), (8, -1),
                       (-sign, -sign), (sign - 1, sign - 1)]
            for src, dst in invalid:
                fixture(model, f"invalid-{src}-to-{dst}", invalid_program(model, src, dst),
                        status=1, diagnostic=ILLEGAL, expectStackBytes=16)
            for (src, dst), mode in product(((3, 14), (2, 2), (4, 16), (8, 2)),
                                            ("masked", "unchecked")):
                fixture(model, f"invalid-{src}-to-{dst}-{mode}",
                        invalid_program(model, src, dst, literal=True, mode=mode),
                        checked=mode != "unchecked", status=1, diagnostic=ILLEGAL,
                        ignore_mask=1024 if mode == "masked" else 0, expectStackBytes=16)
            for src, dst in ((3, 14), (2, 2), (4, 16), (8, 2)):
                fixture(model, f"invalid-before-operand-{src}-to-{dst}",
                        invalid_program(model, src, dst, literal=True, operand=False),
                        status=1, diagnostic=ILLEGAL, expectStackBytes=0)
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
