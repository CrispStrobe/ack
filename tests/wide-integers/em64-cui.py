#!/usr/bin/env python3
"""Qualify unsigned-to-signed EM conversions with Python integer and independent byte oracles.

Every model exercises all legal whole-word source/destination pairs, exact
eight-byte values, checked conversion traps and masked/unchecked low bytes.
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
    """Derive a signed result by integer arithmetic and independently by bytes."""
    source = value.to_bytes(source_size, "little", signed=False)
    sign, modulus = 1 << (8 * dest_size - 1), 1 << (8 * dest_size)
    result = (value + sign) % modulus - sign
    expected = (source + b"\x00" * max(0, dest_size - source_size))[:dest_size]
    require(expected == result.to_bytes(dest_size, "little", signed=True),
            "integer and byte conversion oracles disagree")
    return {"operand": str(value), "operandHex": source.hex(),
            "sourceSize": source_size, "destSize": dest_size,
            "result": str(result), "expectedHex": expected.hex(),
            "overflow": value >= sign}


def values(source_size, dest_size):
    high = (1 << (8 * source_size)) - 1
    result = {0, 1, 3, high - 1, high}
    # Test the unsigned maximum, each signed boundary, and adjacent integers
    # above 2^53 that cannot be represented exactly by a host double.
    for bit in (7, 8, 15, 16, 31, 32, 53, 54, 63, 8 * dest_size - 1):
        for delta in (-1, 0, 1):
            value = (1 << bit) + delta
            if 0 <= value <= high:
                result.add(value)
    result.add(0xFEDCBA9876543210 & high)
    return sorted(result)


def check_bytes(label, width):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def check_guard(model, value=1234):
    return f" loc {value}\n cmi {MODELS[model][0]}\n zne *1\n"


def convert(source_size, dest_size, literal=False):
    return ((f" loc {source_size}\n loc {dest_size}\n" if literal else
             " loe srcsize\n loe dstsize\n") + " cui\n")


def conversion_program(model, source_size, dest_size, mode="checked", *,
                       operands=None, wrong_bit=None, expected_guard=1234,
                       expected_trap=10):
    pointer = MODELS[model][1]
    declarations = [f"srcsize\n con {source_size}\ndstsize\n con {dest_size}\ncaught\n con 0\n"]
    body = [" loc 1024\n sim\n"] if mode == "masked" else []
    records, caught = [], 0
    for index, value in enumerate(values(source_size, dest_size) if operands is None else operands):
        record = oracle(value, source_size, dest_size)
        records.append(record)
        declarations.append(raw(f"a{index}", value, source_size))
        answer = int(record["result"])
        if wrong_bit is not None:
            answer ^= 1 << wrong_bit
        declarations.append(raw(f"e{index}", answer, dest_size))
        for literal in (False, True):
            trapped = record["overflow"] and mode == "checked"
            if trapped:
                body.append(f" lpi $handler\n sig\n asp {pointer}\n")
            body.append(f" loc 1234\n lae a{index}\n loi {source_size}\n"
                        + convert(source_size, dest_size, literal))
            if trapped:
                # CUI consumes its operand and both sizes before ECONV. RTT
                # resumes without a conversion result, exposing the guard.
                caught += 1
                body.append(f" loe caught\n loc {caught}\n bne *1\n")
            else:
                body.append(check_bytes(f"e{index}", dest_size))
            body.append(check_guard(model, expected_guard))
    body.append(f" loe caught\n loc {caught}\n bne *1\n")
    handler = (f" pro $handler,0\n lol 0\n loc {expected_trap}\n bne *2\n"
               " ine caught\n rtt\n2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + "".join(declarations) + finish("".join(body), handler), records


def invalid_program(model, widths, literal=False):
    declarations, body = [], [" zer 16\n"]
    for index, (source_size, dest_size) in enumerate(zip(widths, widths[1:])):
        if literal:
            body.append(f" loc {source_size}\n loc {dest_size}\n cui\n")
        else:
            declarations.append(f"s{index}\n con {source_size}\nd{index}\n con {dest_size}\n")
            body.append(f" loe s{index}\n loe d{index}\n cui\n")
    return prefix(model) + "".join(declarations) + finish("".join(body))


def literal_roundtrip(model, source_size, dest_size, value):
    declarations = raw("value", value, source_size) + raw("expected", value, source_size)
    body = (" loc 1234\n lae value\n" + f" loi {source_size}\n"
            + convert(source_size, dest_size, True) + convert(dest_size, source_size, True)
            + check_bytes("expected", source_size) + check_guard(model))
    return prefix(model) + declarations + finish(body)


def truncating_roundtrip_program(model, mode, literal, value):
    """Narrowing loses high bytes; widening CUI zero-extends the low bytes."""
    word = MODELS[model][0]
    expected = value % (1 << (8 * word))
    octets = value.to_bytes(8, "little")[:word] + b"\x00" * (8 - word)
    require(octets == expected.to_bytes(8, "little"), "round-trip oracles disagree")
    declarations = (raw("value", value) + raw("expected", expected)
                    + f"srcsize\n con 8\ndstsize\n con {word}\n")
    second = (convert(word, 8, True) if literal else
              " loe dstsize\n loe srcsize\n cui\n")
    body = (" loc 1024\n sim\n" if mode == "masked" else "")
    body += (" loc 1234\n lae value\n loi 8\n" + convert(8, word, literal)
             + second + check_bytes("expected", 8) + check_guard(model))
    return prefix(model) + declarations + finish(body)


def uncaught_program(model, dest_size, value, literal=False):
    declarations = raw("value", value) + f"srcsize\n con 8\ndstsize\n con {dest_size}\n"
    return prefix(model) + declarations + finish(
        " lae value\n loi 8\n" + convert(8, dest_size, literal) + f" asp {dest_size}\n")


def mask_restore_program(model):
    word, pointer = MODELS[model]
    value = 1 << (8 * word - 1)
    declarations = (raw("value", value) + raw("expected", value, word)
                    + "caught\n con 0\n" + f"initial\n bss {pointer},0,0\n")
    operand = " loc 1234\n lae value\n loi 8\n" + convert(8, word, True)
    body = (f" lpi $handler\n sig\n lae initial\n sti {pointer}\n"
            + " loc 1024\n sim\n" + operand + check_bytes("expected", word)
            + check_guard(model) + " loe caught\n zne *1\n loc 0\n sim\n"
            + operand + check_guard(model) + " loe caught\n loc 1\n bne *1\n"
            # ECONV consumes the installed handler. Compare SIG's return with
            # the original state instead of assuming a host-specific sentinel.
            + f" lpi $handler\n sig\n lae initial\n loi {pointer}\n cmp\n zne *1\n"
            + operand + check_guard(model) + " loe caught\n loc 2\n bne *1\n")
    handler = (" pro $handler,0\n lol 0\n loc 10\n bne *2\n ine caught\n rtt\n"
               "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + declarations + finish(body, handler)


def transport_program(model, source_size, dest_size):
    value = 12345
    declarations = (raw("value", value, source_size) + raw("expected", value, dest_size)
                    + f"scratch\n bss {dest_size},0,0\n")
    body = (f" loc 1234\n lae value\n loi {source_size}\n"
            + convert(source_size, dest_size, True)
            + f" lae scratch\n sti {dest_size}\n lae scratch\n loi {dest_size}\n"
            + f" cal $echo\n asp {dest_size}\n lfr {dest_size}\n"
            + check_bytes("expected", dest_size) + check_guard(model))
    helper = f" pro $echo,0\n lal 0\n loi {dest_size}\n ret {dest_size}\n end 0\n"
    return prefix(model) + declarations + finish(body, helper)


def literal_values_program(model):
    """LOC is signed syntax but its unsigned source bits must zero-extend."""
    word = MODELS[model][0]
    sign, modulus = 1 << (8 * word - 1), 1 << (8 * word)
    declarations, body, records = [], [], []
    for dest_size in (word, 8):
        operands = (0, 1, sign - 1) if dest_size == word else (-sign, -sign + 1, -1, 0, 1, sign - 1)
        for literal in operands:
            value = literal % modulus
            record = oracle(value, word, dest_size)
            record["literalOperand"] = str(literal)
            index = len(records)
            records.append(record)
            declarations.append(raw(f"expected{index}", int(record["result"]), dest_size))
            body.append(f" loc 1234\n loc {literal}\n" + convert(word, dest_size, True)
                        + check_bytes(f"expected{index}", dest_size) + check_guard(model))
    return prefix(model) + "".join(declarations) + finish("".join(body)), records


def partial_store_program(model, source_size, dest_size, location):
    """STI consumes only the low source-size bytes of the widened value."""
    word, pointer = MODELS[model]
    frame = source_size + pointer
    value = 0xFEDCBA98 & ((1 << (8 * source_size)) - 1)
    declarations = (raw("value", value, source_size) + raw("low", value, source_size)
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


def subword_load_program(model, load_size):
    """LOI zero-extends its small result before a legal whole-word CUI."""
    word = MODELS[model][0]
    value = (1 << (8 * load_size)) - 1
    declarations = raw("value", value, load_size) + raw("expected", value, word)
    body = (f" loc 1234\n lae value\n loi {load_size}\n"
            + convert(word, word, True) + check_bytes("expected", word)
            + check_guard(model))
    return prefix(model) + declarations + finish(body)


def fra_program(model, widths=None):
    declarations = raw("returned", 42)
    helper = " pro $return_value,0\n lae returned\n loi 8\n ret 8\n end 0\n"
    if widths:
        source_size, dest_size = widths
        declarations += raw("value", 7, source_size) + raw("expected", 7, dest_size)
        # All operands are already on the stack when RET sets the FRA, so only
        # CUI can spoil it before LFR. Diagnostic probes use the plain route.
        body = (f" loc 1234\n lae value\n loi {source_size}\n"
                + f" loc {source_size}\n loc {dest_size}\n cal $return_value\n cui\n"
                + " lfr 8\n asp 8\n" + check_bytes("expected", dest_size)
                + check_guard(model))
    else:
        body = " cal $return_value\n lfr 8\n" + check_bytes("returned", 8)
    return prefix(model) + declarations + finish(body, helper)


def first_trap_program(model, first):
    word = MODELS[model][0]
    if first == "conversion":
        # A narrowing/widening pair cannot discard the first range check.
        return literal_roundtrip(model, 8, word, 1 << (8 * word - 1))
    if first == "equal-conversion":
        return literal_roundtrip(model, 8, 8, 1 << 63)
    if first == "arithmetic":
        return prefix(model) + raw("value", -(1 << 63)) + finish(
            " lae value\n loi 8\n ngi 8\n" + convert(8, word, True)
            + f" asp {word}\n")
    # A CUI width error precedes the following explicit conversion trap.
    return prefix(model) + finish(
        " zer 16\n loc 16\n loc 16\n cui\n loc 10\n trp\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--interpreter", type=Path, help="override the staged em_int")
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="prove the predecessor refuses identical valid eight-byte CUI images")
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
              "scope": "Unsigned-to-signed CUI, model-legal 2/4/8 sources and destinations",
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
        result = command([runner, "-n1000000", image])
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
                diagnostic=None, baseline_expect=None, fra_warning=None, publish=True):
        for route in routes:
            name = f"{model}-{label}-{route}"
            image = build(name, source, route, checked)
            check_run(name, interpreter, image, status, diagnostic, fra_warning)
            if publish:
                case = {"name": name, "model": model, "image": image.name,
                        "imageSha256": sha256(image), "expectStatus": status,
                        "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
                if diagnostic:
                    case["expectStderrIncludes"] = diagnostic
                report["runtimeCases"].append(case)
            if baseline and baseline_expect is not None:
                check_run(name + "-baseline", baseline, image, *baseline_expect)

    try:
        for model, (word, _) in MODELS.items():
            widths = [width for width in (2, 4, 8) if width >= word]
            for src, dst in product(widths, repeat=2):
                # Equal-width unsigned values can exceed the SIGNED maximum.
                modes = ("checked", "masked", "unchecked") if src >= dst else ("checked",)
                for mode in modes:
                    label = f"cui-{src}-to-{dst}-{mode}"
                    source, records = conversion_program(model, src, dst, mode)
                    report["oracles"][f"{model}-{label}"] = records
                    old_expect = ((1, ILLEGAL) if (src, dst, mode) == (4, 8, "checked")
                                  else (0, None) if max(src, dst) < 8 else None)
                    fixture(model, label, source, checked=mode != "unchecked",
                            baseline_expect=old_expect)
            for src, dst, mode, value, bit in ((4, 8, "checked", (1 << 32) - 1, 63),
                                               (8, word, "masked", (1 << 53) + 1, 0)):
                source, _ = conversion_program(model, src, dst, mode,
                                                operands=[value], wrong_bit=bit)
                fixture(model, f"wrong-byte-{src}-to-{dst}", source, status=41)
            overflow_value = 1 << (word * 8 - 1)
            for label, kwargs, status in (("wrong-trap", {"expected_trap": 3}, 42),
                                           ("wrong-stack", {"expected_guard": 1235}, 41)):
                source, _ = conversion_program(model, 8, word, operands=[overflow_value], **kwargs)
                fixture(model, label, source, routes=("plain",), status=status)

            # The historical decimal pair key accepts 3/14 and 0/44 as 4/4,
            # 1/12 as 2/2, and 0/24 as 2/4. Extreme signed model words must
            # fail without overflowing host arithmetic or touching the value.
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
            for src, dst in ((word, 8), (8, word)):
                fixture(model, f"literal-roundtrip-{src}-{dst}",
                        literal_roundtrip(model, src, dst, 12345))
                fixture(model, f"call-store-{src}-{dst}", transport_program(model, src, dst))
            for mode, literal, low in product(("masked", "unchecked"),
                                               (False, True), (1, (1 << (8 * word)) - 1)):
                value = (1 << 53) + low
                label = f"truncating-roundtrip-{mode}-{literal}-{low}"
                fixture(model, label, truncating_roundtrip_program(model, mode, literal, value),
                        checked=mode != "unchecked")
            source, records = literal_values_program(model)
            report["oracles"][f"{model}-literal-values"] = records
            fixture(model, "literal-values", source)
            for src, dst in ([(2, 4), (4, 8)] if word == 2 else [(4, 8)]):
                for location in ("lae", "lal", "LEP", "LLP"):
                    fixture(model, f"partial-store-{src}-{dst}-{location}",
                            partial_store_program(model, src, dst, location))
            for location in ("lae", "lal", "LEP", "LLP"):
                fixture(model, f"invalid-store-{location}",
                        partial_store_program(model, 4, 16, location), status=1, diagnostic=ILLEGAL)
            for load_size in (size for size in (1, 2) if size < word):
                fixture(model, f"subword-load-word-conversion-{load_size}",
                        subword_load_program(model, load_size))
            for dst in widths:
                for literal in (False, True):
                    for value in (1 << (dst * 8 - 1), (1 << 64) - 1):
                        label = f"uncaught-{dst}-{value}-{'literal' if literal else 'runtime'}"
                        fixture(model, label, uncaught_program(model, dst, value, literal),
                                status=1, diagnostic=CONVERSION)
            fixture(model, "mask-restored-handler", mask_restore_program(model))
            for first, diagnostic in (("conversion", CONVERSION),
                                      ("equal-conversion", CONVERSION),
                                      ("arithmetic", "Integer overflow"), ("width", ILLEGAL)):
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
