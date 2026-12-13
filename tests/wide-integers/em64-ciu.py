#!/usr/bin/env python3
"""Qualify raw signed-to-unsigned EM conversions with independent integer/byte oracles.

CIU preserves source bits and zero-extends when widening. The C frontend
sign-extends with CII before equal-width CIU where C's conversion requires it.
Legal values never raise ECONV, regardless of the image TEST bit or SIM mask.
Retained linked images use the public Wasm exact64 replay schema.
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


def source_identity():
    result = em["source_metadata"](em["ROOT"],
                                   excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in result.items() if key != "files"}


def oracle(value, source_size, dest_size):
    """Interpret signed source bits, then independently narrow/zero-pad bytes."""
    source = value.to_bytes(source_size, "little", signed=True)
    source_bits = value % (1 << (8 * source_size))
    result = source_bits % (1 << (8 * dest_size))
    expected = (source + b"\x00" * max(0, dest_size - source_size))[:dest_size]
    require(expected == result.to_bytes(dest_size, "little"),
            "integer and byte conversion oracles disagree")
    return {"operand": str(value), "operandHex": source.hex(),
            "sourceSize": source_size, "destSize": dest_size,
            "result": str(result), "expectedHex": expected.hex()}


def values(source_size, dest_size):
    low, high = -(1 << (8 * source_size - 1)), (1 << (8 * source_size - 1)) - 1
    result = {low, low + 1, -3, -1, 0, 1, 3, high - 1, high}
    # Include source/destination boundaries and adjacent exact integers above
    # 2^53, where a floating host representation would lose the low bits.
    for bit in (7, 8, 15, 16, 31, 32, 53, 54, 63, 8 * dest_size - 1):
        for sign, delta in product((-1, 1), (-1, 0, 1)):
            value = sign * (1 << bit) + delta
            if low <= value <= high:
                result.add(value)
    pattern = 0x19D3814AC253B7F1 % (1 << (8 * source_size - 1))
    result.update((pattern, ~pattern))
    return sorted(result)


def check_bytes(label, width):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def check_guard(model, value=1234):
    return f" loc {value}\n cmi {MODELS[model][0]}\n zne *1\n"


def convert(source_size, dest_size, literal=False):
    return ((f" loc {source_size}\n loc {dest_size}\n" if literal else
             " loe srcsize\n loe dstsize\n") + " ciu\n")


def conversion_program(model, source_size, dest_size, mode="checked", *,
                       operands=None, wrong_bit=None, expected_guard=1234):
    declarations = [f"srcsize\n con {source_size}\ndstsize\n con {dest_size}\n"]
    body = [" loc 1024\n sim\n"] if mode == "masked" else []
    records = []
    for index, value in enumerate(values(source_size, dest_size) if operands is None else operands):
        record = oracle(value, source_size, dest_size)
        records.append(record)
        declarations.append(raw(f"a{index}", value, source_size))
        answer = int(record["result"])
        if wrong_bit is not None:
            answer ^= 1 << wrong_bit
        declarations.append(raw(f"e{index}", answer, dest_size))
        for literal in (False, True):
            body.append(f" loc 1234\n lae a{index}\n loi {source_size}\n"
                        + convert(source_size, dest_size, literal)
                        + check_bytes(f"e{index}", dest_size)
                        + check_guard(model, expected_guard))
    return prefix(model) + "".join(declarations) + finish("".join(body)), records


def invalid_program(model, widths, literal=False, mode="checked", operand=True):
    declarations = []
    body = [" loc 1024\n sim\n"] if mode == "masked" else []
    if operand:
        body.append(" zer 16\n")
    for index, (source_size, dest_size) in enumerate(zip(widths, widths[1:])):
        if literal:
            body.append(f" loc {source_size}\n loc {dest_size}\n ciu\n")
        else:
            declarations.append(f"s{index}\n con {source_size}\nd{index}\n con {dest_size}\n")
            body.append(f" loe s{index}\n loe d{index}\n ciu\n")
    return prefix(model) + "".join(declarations) + finish("".join(body))


def roundtrip_program(model, narrow, literal):
    word = MODELS[model][0]
    source_size, dest_size = (8, word) if narrow else (word, 8)
    value = -(1 << 53) + 1 if narrow else -12345
    first = oracle(value, source_size, dest_size)
    result = int(first["result"]) % (1 << (8 * source_size))
    octets = bytes.fromhex(first["expectedHex"])
    expected = (octets + b"\x00" * max(0, source_size - dest_size))[:source_size]
    require(expected == result.to_bytes(source_size, "little"), "round-trip oracles disagree")
    declarations = (raw("value", value, source_size) + raw("expected", result, source_size)
                    + f"srcsize\n con {source_size}\ndstsize\n con {dest_size}\n")
    second = (convert(dest_size, source_size, True) if literal else
              " loe dstsize\n loe srcsize\n ciu\n")
    body = (f" loc 1234\n lae value\n loi {source_size}\n"
            + convert(source_size, dest_size, literal) + second
            + check_bytes("expected", source_size) + check_guard(model))
    return prefix(model) + declarations + finish(body)


def signed_widening_program(model, source_size, dest_size, literal):
    """The frontend's CII-before-CIU sequence differs from raw widening CIU."""
    declarations = [f"srcsize\n con {source_size}\ndstsize\n con {dest_size}\n"]
    body, records = [], []
    for index, value in enumerate((-1, -(1 << (8 * source_size - 1)), -12345, 0, 13)):
        record = oracle(value, source_size, dest_size)
        result = value % (1 << (8 * dest_size))
        source_bytes = value.to_bytes(source_size, "little", signed=True)
        extension = b"\xff" if value < 0 else b"\x00"
        expected = source_bytes + extension * (dest_size - source_size)
        require(expected == result.to_bytes(dest_size, "little"), "signed widening oracles disagree")
        record.update(frontendResult=str(result), frontendExpectedHex=expected.hex())
        records.append(record)
        declarations += [raw(f"a{index}", value, source_size),
                         raw(f"raw{index}", int(record["result"]), dest_size),
                         raw(f"c{index}", result, dest_size)]
        body.append(f" loc 1234\n lae a{index}\n loi {source_size}\n"
                    + convert(source_size, dest_size, literal)
                    + check_bytes(f"raw{index}", dest_size) + check_guard(model))
        sizes = (f" loc {source_size}\n loc {dest_size}\n" if literal else
                 " loe srcsize\n loe dstsize\n")
        same = (f" loc {dest_size}\n loc {dest_size}\n" if literal else
                " loe dstsize\n loe dstsize\n")
        body.append(f" loc 1234\n lae a{index}\n loi {source_size}\n" + sizes
                    + " cii\n" + same + " ciu\n" + check_bytes(f"c{index}", dest_size)
                    + check_guard(model))
    return prefix(model) + "".join(declarations) + finish("".join(body)), records


def literal_values_program(model, literal):
    """Positive LOC 4->8 used to fold to an unsupported eight-byte LDC."""
    word = MODELS[model][0]
    sign = 1 << (8 * word - 1)
    declarations, body, records = [], [], []
    for dest_size in sorted({word, 2 * word, 8}):
        for value in (-sign, -sign + 1, -1, 0, 1, 13, sign - 1):
            record = oracle(value, word, dest_size)
            index = len(records)
            records.append(record)
            declarations += [raw(f"expected{index}", int(record["result"]), dest_size),
                             f"src{index}\n con {word}\ndst{index}\n con {dest_size}\n"]
            sizes = (convert(word, dest_size, True) if literal else
                     f" loe src{index}\n loe dst{index}\n ciu\n")
            body.append(f" loc 1234\n loc {value}\n" + sizes
                        + check_bytes(f"expected{index}", dest_size) + check_guard(model))
    return prefix(model) + "".join(declarations) + finish("".join(body)), records


def direct_ldc_program(model):
    width = 2 * MODELS[model][0]
    return prefix(model) + raw("expected", 13, width) + finish(
        " loc 1234\n ldc 13\n" + check_bytes("expected", width) + check_guard(model))


def frontend_byte_mask_program(model):
    """Retain the CII/CIU/AND peephole used for signed-byte conversions."""
    word = MODELS[model][0]
    declarations, body = [], []
    for index, value in enumerate((0, 1, 0x7f, 0x80, 0xff)):
        declarations.append(raw(f"value{index}", value, 1))
        body.append(f" loc 1234\n lae value{index}\n loi 1\n loc 1\n loc {word}\n cii\n"
                    + convert(word, word, True) + f" loc 255\n and {word}\n"
                    + f" loc {value}\n cmi {word}\n zne *1\n" + check_guard(model))
    return prefix(model) + "\n".join(declarations) + finish("".join(body))


def transport_program(model, source_size, dest_size):
    value = -12345
    result = int(oracle(value, source_size, dest_size)["result"])
    declarations = (raw("value", value, source_size) + raw("expected", result, dest_size)
                    + f"scratch\n bss {dest_size},0,0\n")
    body = (f" loc 1234\n lae value\n loi {source_size}\n"
            + convert(source_size, dest_size, True)
            + f" lae scratch\n sti {dest_size}\n lae scratch\n loi {dest_size}\n"
            + f" cal $echo\n asp {dest_size}\n lfr {dest_size}\n"
            + check_bytes("expected", dest_size) + check_guard(model))
    helper = f" pro $echo,0\n lal 0\n loi {dest_size}\n ret {dest_size}\n end 0\n"
    return prefix(model) + declarations + finish(body, helper)


def partial_store_program(model, source_size, dest_size, location):
    """STI consumes low source-size bytes, leaving the zero extension live."""
    word, pointer = MODELS[model]
    frame = source_size + pointer
    declarations = (raw("value", -12345, source_size) + raw("low", -12345, source_size)
                    + raw("high", 0, dest_size - source_size)
                    + f"scratch\n bss {source_size},0,0\naddress\n con scratch\n")
    address = {"lae": " lae scratch\n", "lal": f" lal -{source_size}\n",
               "LEP": f" {'loe' if pointer == word else 'lde'} address\n",
               "LLP": f" {'lol' if pointer == word else 'ldl'} -{frame}\n"}[location]
    body = (f" lal -{source_size}\n lal -{frame}\n sti {pointer}\n"
            + f" loc 1234\n lae value\n loi {source_size}\n"
            + convert(source_size, dest_size, True) + address + f" sti {source_size}\n"
            + check_bytes("high", dest_size - source_size) + address + f" loi {source_size}\n"
            + check_bytes("low", source_size) + check_guard(model))
    helper = (f" pro $store,{frame}\n" + body
              + f" ret 0\n1\n loc 41\n loc 1\n mon\n end {frame}\n")
    return prefix(model) + declarations + finish(" cal $store\n", helper)


def handler_preservation_program(model, wrong_trap=False):
    word, pointer = MODELS[model]
    declarations = (raw("value", -1) + raw("expected", -1, word)
                    + "caught\n con 0\n" + f"initial\n bss {pointer},0,0\n")
    operand = (" loc 1234\n lae value\n loi 8\n" + convert(8, word, True)
               + check_bytes("expected", word) + check_guard(model))
    body = (f" lpi $handler\n sig\n lae initial\n sti {pointer}\n"
            + " loc 1024\n sim\n" + operand + " loc 10\n trp\n"
            + " loe caught\n zne *1\n loc 0\n sim\n" + operand
            + " loe caught\n zne *1\n loc 1234\n loc 10\n trp\n"
            + check_guard(model) + " loe caught\n loc 1\n bne *1\n"
            # Only the explicit trap consumes the installed handler.
            + f" lpi $handler\n sig\n lae initial\n loi {pointer}\n cmp\n zne *1\n"
            + operand + " loc 1234\n loc 10\n trp\n" + check_guard(model)
            + " loe caught\n loc 2\n bne *1\n")
    expected_trap = 3 if wrong_trap else 10
    helper = (f" pro $handler,0\n lol 0\n loc {expected_trap}\n bne *2\n ine caught\n rtt\n"
              "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + declarations + finish(body, helper)


def fra_program(model, widths=None):
    declarations = raw("returned", 42)
    helper = " pro $return_value,0\n lae returned\n loi 8\n ret 8\n end 0\n"
    if widths:
        source_size, dest_size = widths
        result = int(oracle(-7, source_size, dest_size)["result"])
        declarations += raw("value", -7, source_size) + raw("expected", result, dest_size)
        # All operands predate RET, so only CIU can spoil the FRA before LFR.
        body = (f" loc 1234\n lae value\n loi {source_size}\n"
                + f" loc {source_size}\n loc {dest_size}\n cal $return_value\n ciu\n"
                + " lfr 8\n asp 8\n" + check_bytes("expected", dest_size)
                + check_guard(model))
    else:
        body = " cal $return_value\n lfr 8\n" + check_bytes("returned", 8)
    return prefix(model) + declarations + finish(body, helper)


def first_trap_program(model, first):
    word = MODELS[model][0]
    if first == "arithmetic":
        return prefix(model) + raw("value", -(1 << 63)) + finish(
            " lae value\n loi 8\n ngi 8\n" + convert(8, word, True)
            + f" asp {word}\n")
    if first == "conversion":
        return prefix(model) + raw("value", -1) + finish(
            " lae value\n loi 8\n" + convert(8, word, True)
            + f" asp {word}\n loc 10\n trp\n")
    # Invalid CIU widths must remain ahead of an explicit conversion trap.
    return prefix(model) + finish(
        " zer 16\n loc 16\n loc 16\n ciu\n loc 10\n trp\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--interpreter", type=Path, help="override the staged em_int")
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="prove the predecessor refuses identical valid eight-byte CIU images")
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
    report = {"schemaVersion": 1, "status": "running",
              "scope": "Raw signed-to-unsigned CIU, model-legal whole-word 2/4/8 widths",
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

    def check_run(name, runner, image, status, diagnostic, fra_warning=None):
        messages = work / "int.mess"
        messages.unlink(missing_ok=True)
        try:
            result = command([runner, "-n1000000", image])
        finally:
            # Native core files copy host environment bytes. Runtime diagnostics
            # and image identities are sufficient for this evidence contract.
            (work / "int.core").unlink(missing_ok=True)
        stderr = result.stderr.decode(errors="replace")
        observed = messages.read_text(errors="replace") if messages.is_file() else ""
        ok = (result.returncode == status and result.stdout == b"" and
              (diagnostic in stderr if diagnostic else not stderr))
        if fra_warning is not None:
            ok = ok and (FRA_WARNING in observed) == fra_warning
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stdoutHex": result.stdout.hex(), "stderr": stderr,
                                 "messages": observed, "expectedFraWarning": fra_warning})
        require(ok, f"{name}: wanted {status}, {diagnostic!r}; got {result.returncode}, "
                    f"{stderr!r}, messages {observed!r}")

    def fixture(model, label, source, *, routes=ROUTES, checked=True, status=0,
                diagnostic=None, baseline_expect=None, fra_warning=None, publish=True,
                ignore_mask=0):
        require(type(ignore_mask) is int and 0 <= ignore_mask <= 0xffff,
                "invalid expected ignore mask")
        for route in routes:
            name = f"{model}-{label}-{route}"
            image = build(name, source, route, checked)
            check_run(name, interpreter, image, status, diagnostic, fra_warning)
            if publish:
                case = {"name": name, "model": model, "image": image.name,
                        "imageSha256": sha256(image), "expectStatus": status,
                        "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None,
                        "expectIgnoreMask": ignore_mask}
                if diagnostic:
                    case["expectStderrIncludes"] = diagnostic
                report["runtimeCases"].append(case)
            if baseline and baseline_expect is not None:
                check_run(name + "-baseline", baseline, image, *baseline_expect)

    try:
        for model, (word, _) in MODELS.items():
            widths = [width for width in (2, 4, 8) if width >= word]
            for src, dst in product(widths, repeat=2):
                # Cover every legal pair with checking enabled. Repeat representative
                # widening, narrowing and equal-width cases with ECONV masked and
                # TEST clear; none may ever raise a value-conversion trap.
                modes = (("checked", "masked", "unchecked")
                         if (src, dst) in ((4, 8), (8, word), (8, 8)) else ("checked",))
                for mode in modes:
                    label = f"ciu-{src}-to-{dst}-{mode}"
                    source, records = conversion_program(model, src, dst, mode)
                    report["oracles"][f"{model}-{label}"] = records
                    old_expect = ((1, ILLEGAL) if (src, dst, mode) == (4, 8, "checked")
                                  else (0, None) if max(src, dst) < 8 else None)
                    fixture(model, label, source, checked=mode != "unchecked",
                            baseline_expect=old_expect,
                            ignore_mask=1024 if mode == "masked" else 0)

            for src, dst, value, bit in ((4, 8, -1, 63), (8, word, (1 << 53) + 1, 0)):
                source, _ = conversion_program(model, src, dst, operands=[value], wrong_bit=bit)
                fixture(model, f"wrong-byte-{src}-to-{dst}", source, status=41)
            source, _ = conversion_program(model, 8, word, operands=[-1], expected_guard=1235)
            fixture(model, "wrong-stack", source, routes=("plain",), status=41)
            fixture(model, "wrong-handler-trap", handler_preservation_program(model, True),
                    routes=("plain",), status=42)

            # The decimal dispatch accepted 3/14 and 0/44 as 4/4. Extreme
            # model words must fail without signed host arithmetic or reading
            # the operand. Both dimensions are independently model-word widths.
            sign = 1 << (word * 8 - 1)
            invalid = [(3, 14), (0, 44), (1, 12), (0, 24), (-1, 54),
                       (3, 18), (9, -2), (0, 8), (8, 0), (0, 0),
                       (4, 16), (6, 6), (1, 1), (1, word), (1, 8), (8, 1),
                       (-1, 8), (8, -1), (-sign, -sign), (sign - 1, sign - 1)]
            if word == 4:
                invalid += [(2, 2), (2, 4), (2, 8), (4, 2), (8, 2)]
            for pair in invalid:
                label = "invalid-" + "-to-".join(map(str, pair))
                fixture(model, label, invalid_program(model, pair), status=1, diagnostic=ILLEGAL,
                        baseline_expect=(0, None) if pair == (3, 14) else None)
            static_invalid = [(16, 16), (4, 16, 4), (1, 1), (8, 1, 8), (3, 14)]
            if word == 4:
                static_invalid += [(2, 2), (2, 4, 2)]
            for pair in static_invalid:
                label = "invalid-literal-" + "-to-".join(map(str, pair))
                fixture(model, label, invalid_program(model, pair, True), status=1, diagnostic=ILLEGAL)
            for pair, mode in product(((3, 14), (8, 1), (-sign, -sign)), ("masked", "unchecked")):
                label = "invalid-" + "-to-".join(map(str, pair)) + "-" + mode
                fixture(model, label, invalid_program(model, pair, mode=mode),
                        checked=mode != "unchecked", status=1, diagnostic=ILLEGAL,
                        ignore_mask=1024 if mode == "masked" else 0)
            fixture(model, "invalid-before-operand", invalid_program(model, (3, 14), operand=False),
                    status=1, diagnostic=ILLEGAL)

            for narrow, literal in product((False, True), repeat=2):
                fixture(model, f"roundtrip-{'narrow' if narrow else 'wide'}-{literal}",
                        roundtrip_program(model, narrow, literal))
            for src, dst in ((word, 8), (8, word)):
                fixture(model, f"call-store-{src}-{dst}", transport_program(model, src, dst))
            for src, dst in ((2, 4), (2, 8), (4, 8)) if word == 2 else ((4, 8),):
                for literal in (False, True):
                    source, records = signed_widening_program(model, src, dst, literal)
                    label = f"frontend-sequence-{src}-{dst}-{literal}"
                    report["oracles"][f"{model}-{label}"] = records
                    fixture(model, label, source, baseline_expect=(0, None) if dst < 8 else None)
            for literal in (False, True):
                source, records = literal_values_program(model, literal)
                label = f"literal-values-{'literal' if literal else 'runtime'}-widths"
                report["oracles"][f"{model}-{label}"] = records
                fixture(model, label, source)
            fixture(model, "direct-ldc-control", direct_ldc_program(model),
                    status=1 if word == 4 else 0,
                    diagnostic=ILLEGAL if word == 4 else None,
                    baseline_expect=(1, ILLEGAL) if word == 4 else (0, None))
            fixture(model, "frontend-byte-mask", frontend_byte_mask_program(model),
                    baseline_expect=(0, None))
            for src, dst in ([(2, 4), (4, 8)] if word == 2 else [(4, 8)]):
                for location in ("lae", "lal", "LEP", "LLP"):
                    fixture(model, f"partial-store-{src}-{dst}-{location}",
                            partial_store_program(model, src, dst, location))
            fixture(model, "mask-restored-handler", handler_preservation_program(model))
            for first, diagnostic in (("arithmetic", "Integer overflow"),
                                      ("conversion", CONVERSION), ("width", ILLEGAL)):
                fixture(model, f"first-trap-{first}", first_trap_program(model, first),
                        status=1, diagnostic=diagnostic)
            for pair in ((4, 8), (8, word), (8, 8)):
                fixture(model, f"fra-{pair[0]}-{pair[1]}", fra_program(model, pair),
                        routes=("plain",), fra_warning=True, publish=False)
            fixture(model, "fra-positive-control", fra_program(model), routes=("plain",),
                    fra_warning=False, publish=False)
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
