#!/usr/bin/env python3
"""Qualify full EM CIF and CUF against independently rounded IEEE bytes.

Compare guest binary32 and binary64 results as raw bytes. No host float
participates in the expected values, including the double-rounding controls.
Retained images and runtime contracts also drive the public Wasm replay.
"""

import argparse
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
# Each integer is one above the midpoint between adjacent binary32 values.
# Passing it through binary64 first yields the lower neighbor instead.
COUNTEREXAMPLES = {"cif": (4611686293305294849, "0100805e"),
                   "cuf": (9223372586610589697, "0100005f")}


def source_identity():
    result = em["source_metadata"](em["ROOT"],
                                   excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in result.items() if key != "files"}


def oracle(op, value, source_size, dest_size):
    """Round the mathematical integer to nearest, ties to even, then pack."""
    source = value.to_bytes(source_size, "little", signed=op == "cif")
    fraction_bits, bias = {4: (23, 127), 8: (52, 1023)}[dest_size]
    magnitude = abs(value)
    discarded = max(0, magnitude.bit_length() - 1 - fraction_bits)
    unit = 1 << discarded
    quotient, remainder = divmod(magnitude, unit)
    if remainder * 2 > unit or (remainder * 2 == unit and quotient % 2):
        quotient += 1
    rounded = quotient * unit
    # Recomputing the exponent after rounding also covers carries to 2^64.
    bits = 0
    if rounded:
        exponent = rounded.bit_length() - 1
        fraction = ((rounded - (1 << exponent)) << fraction_bits) >> exponent
        bits = ((exponent + bias) << fraction_bits) | fraction
        if value < 0:
            bits |= 1 << (8 * dest_size - 1)
    return {"operation": op, "operand": str(value), "operandHex": source.hex(),
            "sourceSize": source_size, "destSize": dest_size,
            "discardedBits": discarded, "tie": remainder * 2 == unit,
            "roundedInteger": str(-rounded if value < 0 else rounded),
            "expectedHex": bits.to_bytes(dest_size, "little").hex()}


def values(op, source_size, dest_size):
    """Include even and odd ties, both neighbors, and each sign in range."""
    limit = 1 << (8 * source_size - (op == "cif"))
    low, high = (-limit if op == "cif" else 0), limit - 1
    candidates = {low, low + 1, high - 1, high, -1, 0, 1, 3, -3, 0x19D3814AC253B7F1}
    precision = {4: 24, 8: 53}[dest_size]
    for bit in (15, 16, 24, 30, 31, 32, 53, 62, 63):
        base = 1 << bit
        centers = [base]
        if bit >= precision:
            half = 1 << (bit - precision)
            centers.extend((base + half, base + 3 * half))
        for center, sign, delta in product(centers, (-1, 1), (-1, 0, 1)):
            candidates.add(sign * center + delta)
    return sorted(value for value in candidates if low <= value <= high)


def check_bytes(label, width):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def check_guard(model, value=1234):
    return f" loc {value}\n cmi {MODELS[model][0]}\n zne *1\n"


def convert(op, src, dst, literal=True):
    return ((f" loc {src}\n loc {dst}\n" if literal else
             " loe srcsize\n loe dstsize\n") + f" {op}\n")


def expected(label, record, wrong_bit=None):
    bits = int.from_bytes(bytes.fromhex(record["expectedHex"]), "little")
    if wrong_bit is not None:
        bits ^= 1 << wrong_bit
    return raw(label, bits, record["destSize"])


def conversion_program(model, op, src, dst, mode="checked", *, operands=None,
                       wrong_bit=None, guard=1234):
    declarations = [f"srcsize\n con {src}\ndstsize\n con {dst}\n"]
    body = [" loc 1024\n sim\n"] if mode == "masked" else []
    records = []
    for index, value in enumerate(values(op, src, dst) if operands is None else operands):
        record = oracle(op, value, src, dst)
        records.append(record)
        declarations += [raw(f"a{index}", value, src), expected(f"e{index}", record, wrong_bit)]
        for literal in (False, True):
            body.append(f" loc 1234\n lae a{index}\n loi {src}\n"
                        + convert(op, src, dst, literal) + check_bytes(f"e{index}", dst)
                        + check_guard(model, guard))
    return prefix(model) + "".join(declarations) + finish("".join(body)), records


def invalid_program(model, op, src, dst, *, literal=False, mode="checked", operand=True):
    body = " loc 1024\n sim\n" if mode == "masked" else ""
    if operand:
        body += " zer 16\n"
    declarations = "" if literal else f"srcsize\n con {src}\ndstsize\n con {dst}\n"
    return prefix(model) + declarations + finish(body + convert(op, src, dst, literal))


def zero_program(model, dst):
    """Only legal CIF destinations may be rewritten to ZRF."""
    word = MODELS[model][0]
    body = " loc 1234\n loc 0\n" + convert("cif", word, dst)
    if dst in (4, 8):
        return prefix(model) + raw("zero", 0, dst) + finish(
            body + check_bytes("zero", dst) + check_guard(model))
    return prefix(model) + finish(body + " loc 10\n trp\n")


def transport_program(model, op, dst):
    value = COUNTEREXAMPLES[op][0]
    if op == "cif":
        value = -value
    declarations = (raw("value", value) + expected("answer", oracle(op, value, 8, dst))
                    + f"scratch\n bss {dst},0,0\n")
    body = (" loc 1234\n lae value\n loi 8\n" + convert(op, 8, dst)
            + f" lae scratch\n sti {dst}\n lae scratch\n loi {dst}\n"
            + f" cal $echo\n asp {dst}\n lfr {dst}\n"
            + check_bytes("answer", dst) + check_guard(model))
    helper = f" pro $echo,0\n lal 0\n loi {dst}\n ret {dst}\n end 0\n"
    return prefix(model) + declarations + finish(body, helper)


def handler_program(model, op, wrong_trap=False):
    """Precision loss leaves the handler installed for the explicit ECONV."""
    pointer = MODELS[model][1]
    value = COUNTEREXAMPLES[op][0]
    declarations = (raw("value", value) + expected("answer", oracle(op, value, 8, 4))
                    + "caught\n con 0\n")
    operand = (" loc 1234\n lae value\n loi 8\n" + convert(op, 8, 4)
               + check_bytes("answer", 4) + check_guard(model))
    body = (f" lpi $handler\n sig\n asp {pointer}\n loc 1024\n sim\n" + operand
            + " loc 10\n trp\n loe caught\n zne *1\n loc 0\n sim\n" + operand
            + " loe caught\n zne *1\n loc 1234\n loc 10\n trp\n"
            + check_guard(model) + " loe caught\n loc 1\n bne *1\n")
    trap = 3 if wrong_trap else 10
    helper = (f" pro $handler,0\n lol 0\n loc {trap}\n bne *2\n ine caught\n rtt\n"
              "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + declarations + finish(body, helper)


def fra_program(model, op=None, dst=4):
    declarations = raw("returned", 42)
    helper = " pro $return_value,0\n lae returned\n loi 8\n ret 8\n end 0\n"
    if op is None:
        body = " cal $return_value\n lfr 8\n" + check_bytes("returned", 8)
    else:
        # Preload both widths and the operand, so only the conversion can
        # invalidate the return value. A refusal leaves the operand in place.
        value = COUNTEREXAMPLES[op][0]
        declarations += raw("value", value)
        body = f" lae value\n loi 8\n loc 8\n loc {dst}\n cal $return_value\n {op}\n"
        if dst in (4, 8):
            declarations += expected("answer", oracle(op, value, 8, dst))
            body += " lfr 8\n asp 8\n" + check_bytes("answer", dst)
    return prefix(model) + declarations + finish(body, helper)


def first_trap_program(model, op, first):
    if first == "arithmetic":
        return prefix(model) + raw("value", -(1 << 63)) + finish(
            " lae value\n loi 8\n ngi 8\n" + convert(op, 8, 4) + " asp 4\n")
    if first == "explicit":
        return prefix(model) + raw("value", COUNTEREXAMPLES[op][0]) + finish(
            " lae value\n loi 8\n" + convert(op, 8, 4) + " asp 4\n loc 10\n trp\n")
    return prefix(model) + finish(
        " zer 16\n" + convert(op, 3, 14) + " loc 10\n trp\n")


def trap_registers(path):
    """Read only required numeric registers. Never retain native core bytes."""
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
                        help="prove the predecessor accepts narrow and refuses eight-byte CIF/CUF images")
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
              "scope": "CIF and CUF, whole-word integers to IEEE binary32 and binary64",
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
        messages.unlink(missing_ok=True)
        observed = {}
        try:
            result = command([runner, "-n1000000", image])
            if diagnostic and contract:
                observed = trap_registers(core)
        finally:
            core.unlink(missing_ok=True)
        stderr = result.stderr.decode(errors="replace")
        warnings = messages.read_text(errors="replace") if messages.is_file() else ""
        if "expectFraWarning" in contract:
            observed["expectFraWarning"] = FRA_WARNING in warnings
        ok = (result.returncode == status and result.stdout == b"" and
              (diagnostic in stderr if diagnostic else not stderr) and
              all(observed[key] == value for key, value in contract.items()))
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stdoutHex": result.stdout.hex(), "stderr": stderr,
                                 "messages": warnings, "observed": observed})
        require(ok, f"{name}: wanted {status}, {diagnostic!r}, {contract}; got "
                    f"{result.returncode}, {stderr!r}, {observed}, messages {warnings!r}")

    def fixture(model, label, source, *, routes=ROUTES, checked=True, status=0,
                diagnostic=None, baseline_expect=None, ignore_mask=0, zero_dst=None,
                **contract):
        for route in routes:
            name = f"{model}-{label}-{route}"
            image = build(name, source, route, checked)
            if zero_dst is not None and route != "plain":
                decoded = command([lib / "em_decode", image.with_suffix(".m")])
                ops = [line.split() for line in decoded.stdout.decode().splitlines()
                       if line.split() and line.split()[0] in ("zrf", "cif")]
                wanted = [["zrf", str(zero_dst)]] if zero_dst in (4, 8) else [["cif"]]
                require(decoded.returncode == 0 and ops == wanted,
                        f"{name}: expected {wanted}, decoded {ops}")
                report["fixtures"][-1]["conversionInstructions"] = ops
            if diagnostic:
                contract["expectIgnoreMask"] = ignore_mask
            check_run(name, interpreter, image, status, diagnostic, contract)
            case = {"name": name, "model": model, "image": image.name,
                    "imageSha256": sha256(image), "expectStatus": status,
                    "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None,
                    "expectIgnoreMask": ignore_mask, **contract}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            report["runtimeCases"].append(case)
            if baseline and baseline_expect is not None:
                check_run(name + "-baseline", baseline, image, *baseline_expect, {})

    try:
        for model, (word, _) in MODELS.items():
            for dst in (4, 8, 16, 2, 0):
                valid = dst in (4, 8)
                fixture(model, f"cif-zero-{dst}", zero_program(model, dst), zero_dst=dst,
                        status=0 if valid else 1, diagnostic=None if valid else ILLEGAL)
            fixture(model, "fra-control", fra_program(model),
                    routes=("plain",), expectFraWarning=False)
            for op, (value, direct_hex) in COUNTEREXAMPLES.items():
                for dst in (4, 8):
                    fixture(model, f"{op}-fra-{dst}", fra_program(model, op, dst),
                            routes=("plain",), expectFraWarning=True)
                    fixture(model, f"{op}-call-store-{dst}", transport_program(model, op, dst))
                fixture(model, f"{op}-fra-invalid", fra_program(model, op, 16),
                        status=1, diagnostic=ILLEGAL, expectFraDefined=False,
                        expectFraSize=8, expectStackBytes=8)
                fixture(model, f"{op}-handler", handler_program(model, op))
                fixture(model, f"{op}-wrong-handler", handler_program(model, op, True),
                        routes=("plain",), status=42)
                for first, diagnostic in (("arithmetic", "Integer overflow"),
                                          ("explicit", CONVERSION), ("width", ILLEGAL)):
                    fixture(model, f"{op}-first-{first}", first_trap_program(model, op, first),
                            status=1, diagnostic=diagnostic)

                widths = (2, 4, 8) if word == 2 else (4, 8)
                for src, dst in product(widths, (4, 8)):
                    modes = ("checked", "masked", "unchecked") if src == 8 else ("checked",)
                    for mode in modes:
                        label = f"{op}-{src}-to-{dst}-{mode}"
                        source, records = conversion_program(model, op, src, dst, mode)
                        report["oracles"][f"{model}-{label}"] = records
                        fixture(model, label, source, checked=mode != "unchecked",
                                baseline_expect=(1, ILLEGAL) if src == 8 else (0, None),
                                ignore_mask=1024 if mode == "masked" else 0)

                require(value in values(op, 8, 4) and oracle(op, value, 8, 4)["expectedHex"] == direct_hex,
                        f"missing {op} single-rounding counterexample")
                for dst, bit in ((4, 0), (8, 63)):
                    source, _ = conversion_program(model, op, 8, dst, operands=[value], wrong_bit=bit)
                    fixture(model, f"{op}-wrong-byte-{dst}", source, status=41)
                source, _ = conversion_program(model, op, 8, 4, operands=[value], guard=1235)
                fixture(model, f"{op}-wrong-stack", source, routes=("plain",), status=41)

                # The old decimal dispatch aliases 3->14 with 4->4. Verify
                # refusal also precedes operand access, SIM and TEST flags.
                sign = 1 << (8 * word - 1)
                invalid = [(3, 14), (3, 18), (0, 44), (-1, 54), (7, 14), (7, 18),
                           (0, 8), (8, 0), (1, 4), (1, 8), (8, 1), (8, 2),
                           (4, 16), (6, 4), (4, 6), (16, 8), (-1, 8), (8, -1),
                           (-sign, -sign), (sign - 1, sign - 1)]
                if word == 4:
                    invalid += [(2, 4), (2, 8)]
                for src, dst in invalid:
                    fixture(model, f"{op}-invalid-{src}-to-{dst}",
                            invalid_program(model, op, src, dst), status=1, diagnostic=ILLEGAL,
                            baseline_expect=(0, None) if (src, dst) == (3, 14) else None,
                            expectStackBytes=16)
                for src, dst in ((3, 14), (1, 8), (8, 2), (8, 16)):
                    fixture(model, f"{op}-invalid-literal-{src}-to-{dst}",
                            invalid_program(model, op, src, dst, literal=True),
                            status=1, diagnostic=ILLEGAL, expectStackBytes=16)
                for pair, mode in product(((3, 14), (8, 1)), ("masked", "unchecked")):
                    fixture(model, f"{op}-invalid-{pair[0]}-to-{pair[1]}-{mode}",
                            invalid_program(model, op, *pair, mode=mode),
                            checked=mode != "unchecked", status=1, diagnostic=ILLEGAL,
                            ignore_mask=1024 if mode == "masked" else 0, expectStackBytes=16)
                fixture(model, f"{op}-invalid-before-operand",
                        invalid_program(model, op, 3, 14, operand=False),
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
