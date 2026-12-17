#!/usr/bin/env python3
"""Qualify full-EM exact64 transport, comparisons and signed arithmetic with Python integer oracles.

No C frontend width or pointer model changes are assumed. Complete readable EM
programs are encoded, optimized, assembled, and executed in EM22/24/44. Optional
baseline tools prove the original refusals, narrow-image identity, and old-reader
compatibility. The retained images also feed the public Wasm runner checks.
"""

import argparse
import hashlib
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
from em64_signed_peepholes import peephole_cases

MODELS = {"em22": (2, 2), "em24": (2, 4), "em44": (4, 4)}
SIGNED = [-(1 << 63), -(1 << 63) + 1, -(1 << 53) - 1, -(1 << 32), -1,
          0, 1, (1 << 31) - 1, 1 << 32, (1 << 53) - 1, 1 << 53,
          (1 << 53) + 1, (1 << 63) - 2, (1 << 63) - 1]
UNSIGNED = [0, 1, (1 << 31) - 1, 1 << 31, (1 << 32) - 1, 1 << 32,
            (1 << 53) - 1, 1 << 53, (1 << 53) + 1, (1 << 63) - 1,
            1 << 63, (1 << 63) + 1, (1 << 64) - 2, (1 << 64) - 1]
MASK = (1 << 64) - 1
ODD = 'Illegal odd or zero argument'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def prefix(model):
    word, pointer = MODELS[model]
    return " mes 2,%d,%d\n exp $_m_a_i_n\n" % (word, pointer)


def finish(body, helpers=""):
    return (" pro $_m_a_i_n,0\n" + body +
            " loc 0\n loc 1\n mon\n1\n loc 41\n loc 1\n mon\n end 0\n" + helpers)


def raw(label, value, width=8):
    data = (value & ((1 << (width * 8)) - 1)).to_bytes(width, "little")
    return label + "\n rom " + ",".join("%dU1" % b for b in data) + "\n"


def transport(model):
    declarations, body, oracle = [], [], []
    values = [("I", x) for x in SIGNED] + [("U", x) for x in UNSIGNED]
    for index, (kind, value) in enumerate(values):
        label = "v%d" % index
        expected = "e%d" % index
        declarations.append(label + "\n %s %d%s8\n" %
                            ("con" if index % 2 else "rom", value, kind))
        declarations.append(raw(expected, value))
        load = " lae %s\n loi 8\n" % label
        check = " lae %s\n loi 8\n cms 8\n zne *1\n" % expected
        body.extend([load + check,
                     load + " lae scratch\n sti 8\n lae scratch\n loi 8\n" + check,
                     load + " cal $echo\n asp 8\n lfr 8\n" + check])
        oracle.append({"kind": kind, "decimal": str(value),
                       "bytesHex": (value & MASK).to_bytes(8, "little").hex()})
    # More than 255 consecutive bytes exercise descriptor splitting and repeat.
    declarations.append("large\n con " + ",".join("%dU8" % x for x in range(40)) + "\n")
    declarations.append("repeated\n bss 24,18446744073709551615U8,1\n")
    declarations.append(raw("repeatvalue", MASK))
    for offset in (0, 8, 16):
        body.append(" lae repeated+%d\n loi 8\n lae repeatvalue\n loi 8\n cms 8\n zne *1\n" % offset)
    for index in (31, 32, 39):
        label = "splitvalue%d" % index
        declarations.append(raw(label, index))
        body.append(" lae large+%d\n loi 8\n lae %s\n loi 8\n cms 8\n zne *1\n" %
                    (index * 8, label))
    declarations.append("scratch\n bss 8,0,0\n")
    helper = " pro $echo,0\n lal 0\n loi 8\n ret 8\n end 0\n"
    return prefix(model) + "".join(declarations) + finish("".join(body), helper), oracle


def binary_file_transport(model):
    values = [
        ("I", 0), ("I", 1), ("I", -1), ("I", -(1 << 63)), ("I", (1 << 63) - 1),
        ("U", (1 << 32) - 1), ("U", 1 << 32), ("U", (1 << 32) + 1),
        ("U", (1 << 53) - 1), ("U", 1 << 53), ("U", (1 << 53) + 1),
        ("U", 1 << 63), ("U", MASK), ("U", 0x0123456789ABCDEF),
    ]
    word, pointer = MODELS[model]
    length = len(values) * 8
    declarations = (
        "inputname\n rom 'records.bin',0\noutputname\n rom 'result.bin',0\n"
        f"inputfd\n bss {word},0,0\noutputfd\n bss {word},0,0\n"
        f"extra\n bss {word},0,0\nrecords\n bss {length},0,0\n"
        + raw("increment", 1) + raw("decrement", -1)
        + raw("filelength", length, pointer) + raw("onebyte", 1, pointer)
    )
    body = [
        " loc 0\n lae inputname\n loc 5\n mon\n zne *1\n ste inputfd\n",
        f" lae filelength\n loi {pointer}\n lae records\n loe inputfd\n loc 3\n mon\n zne *1\n"
        f" lae filelength\n loi {pointer}\n cmu {pointer}\n zne *2\n",
        f" lae onebyte\n loi {pointer}\n lae extra\n loe inputfd\n loc 3\n mon\n zne *1\n"
        f" zer {pointer}\n cmu {pointer}\n zne *2\n",
        " loe inputfd\n loc 6\n mon\n zne *1\n",
    ]
    input_records, output_records, oracle = [], [], []
    for index, (kind, value) in enumerate(values):
        # Keep the signed ADI within range. Unsigned records use its bit result.
        delta = -1 if value == (1 << 63) - 1 else 1
        step = "decrement" if delta < 0 else "increment"
        address = f"records+{index * 8}"
        body.append(f" lae {address}\n loi 8\n lae {step}\n loi 8\n adi 8\n lae {address}\n sti 8\n")
        source = value.to_bytes(8, "little", signed=kind == "I")
        result = ((value + delta) & MASK).to_bytes(8, "little")
        input_records.append(source)
        output_records.append(result)
        oracle.append({"kind": kind, "decimal": str(value), "delta": str(delta),
                       "inputHex": source.hex(), "outputHex": result.hex()})
    body.extend([
        " loc 384\n lae outputname\n loc 8\n mon\n zne *1\n ste outputfd\n",
        f" lae filelength\n loi {pointer}\n lae records\n loe outputfd\n loc 4\n mon\n zne *1\n"
        f" lae filelength\n loi {pointer}\n cmu {pointer}\n zne *1\n",
        " loe outputfd\n loc 6\n mon\n zne *1\n bra *3\n"
        "2\n loc 42\n loc 1\n mon\n3\n",
    ])
    return (prefix(model) + declarations + finish("".join(body)), b"".join(input_records),
            b"".join(output_records), oracle)


def comparisons(model, wrong=False):
    declarations, body, oracle = [], [], []
    rng = random.Random(0x454D3634)
    for kind, values, instruction in (("I", SIGNED, "cmi"), ("U", UNSIGNED, "cmu")):
        pairs = list(itertools.product(values, repeat=2))
        for unused in range(32):
            a, b = rng.getrandbits(64), rng.getrandbits(64)
            if kind == "I":
                a = a if a < (1 << 63) else a - (1 << 64)
                b = b if b < (1 << 63) else b - (1 << 64)
            pairs.append((a, b))
        for a, b in pairs:
            index = len(oracle)
            left, right = "a%d" % index, "b%d" % index
            declarations.extend([raw(left, a), raw(right, b)])
            expected = (a > b) - (a < b)
            observed_oracle = expected + 1 if wrong and index == 0 else expected
            body.append(" lae %s\n loi 8\n lae %s\n loi 8\n %s 8\n"
                        " loc %d\n cmi %d\n zne *1\n" %
                        (left, right, instruction, observed_oracle, MODELS[model][0]))
            oracle.append({"instruction": instruction, "left": str(a), "right": str(b),
                           "expected": expected})
    return prefix(model) + "".join(declarations) + finish("".join(body)), oracle


def narrow(model):
    word = MODELS[model][0]
    text = prefix(model) + "small\n rom -1I1,255U1,-32768I2,65535U2,-2147483648I4,4294967295U4\n"
    text += raw("expected", 0xFFFF8000FFFF, 6)
    body = " lae small\n loi 6\n lae expected\n loi 6\n cms 6\n zne *1\n" if word == 2 else ""
    # Word-sized signed and unsigned order remain independent controls.
    body += " loc -1\n loc 1\n cmi %d\n loc -1\n cmi %d\n zne *1\n" % (word, word)
    body += " loc -1\n loc 1\n cmu %d\n loc 1\n cmi %d\n zne *1\n" % (word, word)
    return text + finish(body)


def signed_arithmetic(model, operation, mode, wrong=False):
    """Compute mathematical results first, then compare guest bytes or trap 3."""
    low, high = -(1 << 63), (1 << 63) - 1
    values = sorted(set(SIGNED + [-((1 << 32) - 1), (1 << 32) - 1, 1]))
    pairs = ((value,) for value in values) if operation == "ngi" else itertools.product(values, repeat=2)
    if wrong:
        pairs = [(low + 1,)] if operation == "ngi" else [((1 << 32) - 1, 1)]
    declarations, body, oracle = ["caught\n con 0\n"], [], []
    if mode == "masked":
        body.append(" loc 8\n sim\n")
    pointer = MODELS[model][1]
    caught = 0
    for operands in pairs:
        if operation == "adi":
            answer = operands[0] + operands[1]
        elif operation == "sbi":
            answer = operands[0] - operands[1]
        else:
            answer = -operands[0]
        overflow = not low <= answer <= high
        if not overflow and mode != "checked":
            continue
        index = len(oracle)
        # Keep a word below the operands to check both normal and RTT stack effects.
        body.append(" loc 1234\n")
        if overflow and mode == "checked":
            body.append(f" lpi $handler\n sig\n asp {pointer}\n")
        for number, value in enumerate(operands):
            label = f"v{index}x{number}"
            declarations.append(raw(label, value))
            body.append(f" lae {label}\n loi 8\n")
        body.append(f" {operation} 8\n")
        if overflow and mode == "checked":
            caught += 1
            body.append(f" loe caught\n loc {caught}\n bne *1\n")
        else:
            label = f"e{index}"
            declarations.append(raw(label, answer ^ (1 << 63) if wrong else answer))
            body.append(f" lae {label}\n loi 8\n cms 8\n zne *1\n")
        body.append(" loc 1234\n bne *1\n")
        oracle.append({"operands": [str(value) for value in operands], "result": str(answer),
                       "overflow": overflow, "lowBytesHex": (answer & MASK).to_bytes(8, "little").hex()})
    # The instruction consumes its operands before entering the handler. RTT resumes at
    # the following instruction without pushing a result.
    handler = (" pro $handler,0\n lol 0\n loc 3\n bne *2\n ine caught\n rtt\n"
               "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + "".join(declarations) + finish("".join(body), handler), oracle


def runtime_widths(model):
    """Load the operand width from writable EM data for the stack-size form."""
    declarations, body = [], []
    widths = (2, 4, 8) if MODELS[model][0] == 2 else (4, 8)
    for width in widths:
        left, right = (1 << (width * 8 - 2)) - 1, 2
        declarations.extend((f"width{width}\n con {width}\n",
                             raw(f"left{width}", left, width), raw(f"right{width}", right, width)))
        for operation, answer in (("adi", left + right), ("sbi", left - right), ("ngi", -left)):
            body.append(f" loc 1234\n lae left{width}\n loi {width}\n")
            if operation != "ngi":
                body.append(f" lae right{width}\n loi {width}\n")
            label = f"expected{operation}{width}"
            declarations.append(raw(label, answer, width))
            body.append(f" loe width{width}\n {operation}\n lae {label}\n loi {width}\n"
                        f" cms {width}\n zne *1\n loc 1234\n bne *1\n")
    return prefix(model) + "".join(declarations) + finish("".join(body))


def signed_checks(model, build, execute, oracles, baseline):
    for route in ("plain", "em_opt", "em_opt2"):
        name = f"{model}-signed-runtime-widths-{route}"
        execute(name, model, build(name, runtime_widths(model), route))
    for suffix, program, status, diagnostic in peephole_cases(model, prefix, finish, raw):
        for route in ("plain", "em_opt", "em_opt2"):
            name = f"{model}-signed-{suffix}-{route}"
            execute(name, model, build(name, program, route), status, diagnostic)
    for operation in ("adi", "sbi", "ngi"):
        for mode in ("checked", "masked", "unchecked"):
            program, oracle = signed_arithmetic(model, operation, mode)
            oracles[f"{model}-{operation}-{mode}"] = oracle
            for route in ("plain", "em_opt", "em_opt2"):
                name = f"{model}-signed-{operation}-{mode}-{route}"
                image = build(name, program, route, test_flag=mode != "unchecked")
                execute(name, model, image)
        program, _ = signed_arithmetic(model, operation, "checked", wrong=True)
        for route in ("plain", "em_opt", "em_opt2"):
            name = f"{model}-signed-{operation}-wrong-high-bit-{route}"
            image = build(name, program, route)
            execute(name, model, image, 41)
            if baseline:
                execute(name + " baseline refusal", model, image, 1, ODD,
                        stage=baseline, publish=False)
        # These must abort as EIOVFL even without an installed handler.
        operands = {"adi": ((1 << 63) - 1, 1), "sbi": (0, -(1 << 63)), "ngi": (-(1 << 63),)}
        data, body = [], []
        for index, value in enumerate(operands[operation]):
            data.append(raw(f"a{index}", value))
            body.append(f" lae a{index}\n loi 8\n")
        program = prefix(model) + "".join(data) + finish("".join(body) + f" {operation} 8\n asp 8\n")
        name = f"{model}-signed-{operation}-uncaught"
        execute(name, model, build(name, program), 1, "Integer overflow")
        name = f"{model}-unsupported-{operation}16"
        program = prefix(model) + finish(" zer 16\n" * len(operands[operation]) + f" {operation} 16\n asp 16\n")
        execute(name, model, build(name, program), 1, ODD)


def file_hex(files):
    return {name: data.hex() for name, data in files.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--baseline-staging", type=Path)
    parser.add_argument("--baseline-source", type=Path)
    parser.add_argument("--signed-only", action="store_true",
                        help="run only signed ADI/SBI/NGI, optionally against pre-signed baseline tools")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    require(not (output / "qualification.json").exists(), "use a fresh evidence directory")
    (output / "tmp").mkdir(exist_ok=True)
    env = dict(os.environ, TMPDIR=str(output / "tmp"), TMP=str(output / "tmp"))
    # Fatal guest traps preserve the EM environment in int.core.
    runtime_env = {"LC_ALL": "C", "PATH": os.defpath, "TMPDIR": env["TMPDIR"]}
    staging = args.staging.resolve()
    baseline = args.baseline_staging.resolve() if args.baseline_staging else None
    tools = {}
    for stage in [staging] + ([baseline] if baseline else []):
        for name in ("em_encode", "em_decode", "em_opt", "em_opt2", "em_ass", "em_int"):
            path = stage / "lib/ack" / name
            require(path.is_file(), "missing tool: " + str(path))
            tools[str(path)] = sha256(path)
    source = source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS + ("bdos.img",))
    report = {"schemaVersion": 1, "status": "running",
              "scope": ("ADI8/SBI8/NGI8" if args.signed_only else
                        "I8/U8 transport, CMI8/CMU8 and ADI8/SBI8/NGI8"),
              "sourceCheckout": {k: v for k, v in source.items() if k != "files"},
              "tools": tools, "checks": [], "commands": [], "runtimeCases": [], "oracles": {}}
    if args.baseline_source:
        report["baselineSource"] = {k: v for k, v in source_metadata(
            args.baseline_source.resolve(), excluded_paths=BUILD_PRODUCTS + ("bdos.img",)).items()
            if k != "files"}

    def run(argv, directory=output, command_env=env):
        result = subprocess.run([str(x) for x in argv], cwd=directory, env=command_env,
                                capture_output=True, timeout=30)
        report["commands"].append({"argv": [str(x) for x in argv], "status": result.returncode,
                                   "stdoutHex": result.stdout.hex(),
                                   "stderr": result.stderr.decode(errors="replace")})
        return result

    def checked(name, condition, **detail):
        report["checks"].append({"name": name, "pass": bool(condition), **detail})
        require(condition, name + ": " + json.dumps(detail))

    def build(name, text, route="plain", stage=staging, refuse=None, test_flag=True):
        sourcefile = output / (name + ".e")
        sourcefile.write_text(text)
        encoded = output / (name + ".k")
        image = output / (name + ".out")
        encoded.unlink(missing_ok=True)
        image.unlink(missing_ok=True)
        result = run([stage / "lib/ack/em_encode", sourcefile, encoded])
        require(result.returncode == 0, "encode failed: " + name)
        compact = encoded
        if route != "plain":
            compact = output / (name + ".m")
            optimized = run([stage / ("lib/ack/" + route), encoded])
            require(optimized.returncode == 0, "optimize failed: " + name)
            compact.write_bytes(optimized.stdout)
        result = run([stage / "lib/ack/em_ass", "-sx", "-+t" if test_flag else "--t", "-o", image, compact])
        if refuse:
            checked(name, result.returncode != 0 and refuse in result.stderr.decode(errors="replace"),
                    status=result.returncode, stderr=result.stderr.decode(errors="replace"))
            return None
        require(result.returncode == 0 and image.is_file(), "assemble failed: " + name)
        return image

    def execute(name, model, image, status=0, diagnostic=None, stage=staging, publish=True,
                input_files=None, expected_files=None):
        directory = output / ("run-%d" % len(report["commands"]))
        directory.mkdir()
        for filename, data in (input_files or {}).items():
            (directory / filename).write_bytes(data)
        result = run([stage / "lib/ack/em_int", "-n1000000", image], directory, command_env=runtime_env)
        if expected_files is not None:
            # int.mess belongs to the interpreter, outside the guest file contract.
            paths = {path.name: path for path in directory.iterdir() if path.name != "int.mess"}
            observed_files = {name: paths[name].read_bytes().hex() for name in paths.keys() & expected_files.keys()}
            checked(name + " exact files", paths.keys() == expected_files.keys()
                    and observed_files == file_hex(expected_files),
                    status=result.returncode, stderr=result.stderr.decode(errors="replace"),
                    filesHex=observed_files, unexpectedFiles=sorted(paths.keys() - expected_files.keys()))
        ok = (result.returncode == status and not result.stdout and
              (diagnostic in result.stderr.decode(errors="replace") if diagnostic else not result.stderr))
        checked(name, ok, status=result.returncode, stderr=result.stderr.decode(errors="replace"),
                imageSha256=sha256(image))
        if publish:
            case = {"name": name, "model": model, "image": image.relative_to(output).as_posix(),
                    "imageSha256": sha256(image), "expectStatus": status,
                    "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            if expected_files is not None:
                case.update(inputFilesHex=file_hex(input_files or {}), expectFilesHex=file_hex(expected_files))
            report["runtimeCases"].append(case)

    try:
        for model in MODELS:
            signed_checks(model, build, execute, report["oracles"], baseline)
            if args.signed_only:
                continue
            image = build(model + "-narrow", narrow(model))
            execute(model + " narrow", model, image)
            if baseline:
                previous = build(model + "-narrow-baseline", narrow(model), stage=baseline)
                checked(model + " unchanged narrow image", image.read_bytes() == previous.read_bytes())
                execute(model + " baseline narrow", model, previous, stage=baseline, publish=False)
                before = prefix(model) + "value\n rom 0I8\n" + finish("")
                build(model + "-baseline-I8", before, stage=baseline,
                      refuse="Size of initializer exceeds loader capability")
                for operation in ("cmi", "cmu"):
                    old_compare = prefix(model) + finish(" zer 8\n zer 8\n %s 8\n asp %d\n" %
                                                        (operation, MODELS[model][0]))
                    old_image = build(model + "-baseline-" + operation + "8", old_compare, stage=baseline)
                    execute(model + " baseline " + operation.upper() + "8 refusal", model, old_image, 1, ODD,
                            stage=baseline, publish=False)
            source, oracle = transport(model)
            report["oracles"][model + "-transport"] = oracle
            compare_source, pair_oracle = comparisons(model)
            report["oracles"][model + "-comparisons"] = pair_oracle
            file_source, file_input, file_output, file_oracle = binary_file_transport(model)
            report["oracles"][model + "-binary-files"] = file_oracle
            for route in ("plain", "em_opt", "em_opt2"):
                name = model + "-binary-files-" + route
                image = build(name, file_source, route)
                inputs = {"records.bin": file_input}
                execute(name, model, image, input_files=inputs,
                        expected_files={**inputs, "result.bin": file_output})
                for scenario, data in (("short", file_input[:-1]), ("extra", file_input + b"\x00")):
                    inputs = {"records.bin": data}
                    execute(name + "-" + scenario, model, image, 42,
                            input_files=inputs, expected_files=inputs)
                name = model + "-transport-" + route
                image = build(name, source, route)
                execute(name, model, image)
                if baseline:
                    execute(name + " legacy reader", model, image, stage=baseline, publish=False)
                name = model + "-comparison-" + route
                image = build(name, compare_source, route)
                execute(name, model, image)
            wrong, unused = comparisons(model, wrong=True)
            image = build(model + "-wrong-oracle", wrong)
            execute(model + " rejects wrong oracle", model, image, 41)
            for suffix, code, message in (
                ("rmi16", " zer 16\n zer 16\n rmi 16\n asp 16\n", ODD),
                ("cui16", " loc 1\n loc %d\n loc 16\n cui\n asp 16\n" % MODELS[model][0], "Illegal instruction"),
                ("cmi16", " zer 16\n zer 16\n cmi 16\n", ODD)):
                image = build(model + "-unsupported-" + suffix, prefix(model) + finish(code))
                execute(model + " unsupported " + suffix, model, image, 1, message)
            for index, literal in enumerate(("9223372036854775808I8", "-9223372036854775809I8",
                                             "18446744073709551616U8", "-1U8", "1I16")):
                refusal = "Size of initializer" if literal.endswith("I16") else "64-bit integer initializer"
                build(model + "-bad-" + str(index), prefix(model) + "bad\n rom " + literal + "\n" + finish(""),
                      refuse=refusal)
        checked("compiler/runtime fingerprints stable", all(sha256(Path(p)) == v for p, v in tools.items()))
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
    finally:
        report["sourceAtEnd"] = {k: v for k, v in source_metadata(
            ROOT, excluded_paths=BUILD_PRODUCTS + ("bdos.img",)).items() if k != "files"}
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
