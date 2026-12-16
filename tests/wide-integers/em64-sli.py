#!/usr/bin/env python3
"""Qualify signed SLI 8, count recovery and checked overflow with Python integers.

Native images retain the public Wasm replay report format. --interpreter lets
a focused interpreter component use the compiler tools of a verified SDK.
"""

import argparse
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
NEGATIVE, OVERSIZED = "Shift over negative distance", "Shift over too large distance"
FRA_WARNING = "Returned function result may be garbled"


def source_identity():
    metadata = em["source_metadata"](em["ROOT"], excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in metadata.items() if key != "files"}


def vectors():
    result = []
    for count in range(64):
        # Exact positive/negative boundaries and their immediate neighbours.
        low, high = MINIMUM // (1 << count), MAXIMUM // (1 << count)
        result.extend((value, count) for value in (0, -1, low, high, low - 1, high + 1)
                      if MINIMUM <= value <= MAXIMUM)
    rng = random.Random(0x534C4938)
    result.extend((rng.randrange(MINIMUM, MAXIMUM + 1), rng.randrange(64)) for _ in range(48))
    return result


def guard(model):
    return f" loc 1234\n cmi {MODELS[model][0]}\n zne *1\n"


def compare(label, width=8):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def arithmetic(model, mode, pairs, wrong=False):
    word, pointer = MODELS[model]
    declarations = ["caught\n con 0\nwidth\n con 8\n"]
    body = [" loc 8\n sim\n"] if mode == "masked" else []
    oracle, caught = [], 0
    for index, (value, count) in enumerate(pairs):
        distance = max(0, min(count, 63))
        product = value * (1 << distance)
        overflow = not MINIMUM <= product <= MAXIMUM
        answer = product ^ (1 << 63) if wrong else product
        declarations.extend((raw(f"v{index}", value), raw(f"c{index}", count, word), raw(f"r{index}", answer)))
        oracle.append({"value": str(value), "count": count, "distance": distance,
                       "mathematicalResult": str(product), "overflow": overflow,
                       "lowBytesHex": (product % (1 << 64)).to_bytes(8, "little").hex()})
        for instruction in (f" loc {count}\n sli 8\n", f" loe c{index}\n loe width\n sli\n"):
            body.append(" loc 1234\n")
            if overflow and mode == "checked":
                body.append(f" lpi $handler\n sig\n asp {pointer}\n")
            body.append(f" lae v{index}\n loi 8\n" + instruction)
            if overflow and mode == "checked":
                caught += 1
                body.append(f" loe caught\n loc {caught}\n bne *1\n")
            else:
                body.append(compare(f"r{index}"))
            body.append(guard(model))
    # RTT resumes after SLI with the value and count consumed, without a result.
    handler = (" pro $handler,0\n lol 0\n loc 3\n bne *2\n ine caught\n rtt\n"
               "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + "".join(declarations) + finish("".join(body), handler), oracle


def transport(model):
    word = MODELS[model][0]
    declarations, body = ["scratch\n bss 8,0,0\n"], []
    for index, (value, count) in enumerate(((MINIMUM, 0), (-1, 63), ((1 << 53) + 1, 7))):
        declarations.extend((raw(f"v{index}", value), raw(f"r{index}", value * (1 << count))))
        load = f" loc 1234\n lae v{index}\n loi 8\n loc {count}\n"
        body.append(load + " sli 8\n lae scratch\n sti 8\n lae scratch\n loi 8\n"
                    + compare(f"r{index}") + guard(model))
        body.append(load + f" cal $calculate\n asp {8 + word}\n lfr 8\n"
                    + compare(f"r{index}") + guard(model))
    helper = f" pro $calculate,0\n lal {word}\n loi 8\n lol 0\n sli 8\n ret 8\n end 0\n"
    return prefix(model) + "".join(declarations) + finish("".join(body), helper)


def narrow(model):
    declarations, body = [], []
    for width in ((2, 4) if MODELS[model][0] == 2 else (4,)):
        declarations.append(f"width{width}\n con {width}\n")
        for index, (value, count) in enumerate(((17, 2), (0, 0), (1, width * 8 - 2))):
            label = f"v{width}x{index}"
            declarations.extend((raw(label + "a", value, width), raw(label + "r", value << count, width)))
            for instruction in (f" sli {width}\n", f" loe width{width}\n sli\n"):
                body.append(f" loc 1234\n lae {label}a\n loi {width}\n loc {count}\n"
                            + instruction + compare(label + "r", width) + guard(model))
    return prefix(model) + "".join(declarations) + finish("".join(body))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--interpreter", type=Path)
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="prove the predecessor refuses the identical valid wide-shift images")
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
    report = {"schemaVersion": 1, "status": "running", "scope": "SLI8 on EM22/24/44",
              "sourceCheckout": source_identity(), "tools": {str(path): sha256(path) for path in tools},
              "checks": [], "runtimeCases": [], "oracles": {}}

    def run(command):
        return subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=30)

    def execute(name, runner, image, status, diagnostic, warning=None, fra=None):
        messages = work / "int.mess"
        messages.unlink(missing_ok=True)
        result = run([runner, "-n1000000", image])
        stderr = result.stderr.decode(errors="replace")
        observed = messages.read_text(errors="replace") if messages.is_file() else ""
        warnings = {w for w in (NEGATIVE, OVERSIZED) if w in observed}
        ok = (result.returncode == status and not result.stdout
              and (diagnostic in stderr if diagnostic else not stderr)
              and warnings == ({warning} if warning else set())
              and (fra is None or (FRA_WARNING in observed) == fra))
        report["checks"].append({"name": name, "pass": ok, "status": result.returncode,
                                 "stdoutHex": result.stdout.hex(), "stderr": stderr,
                                 "messages": observed, "expectedFraWarning": fra})
        em["require"](ok, f"{name}: expected {status}, {diagnostic!r}; got {result.returncode}, "
                      f"{stderr!r}, warnings {warnings!r}")

    def fixture(model, label, source, status=0, diagnostic=None, *, checked=True,
                before=False, warning=None, fra=None):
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
            execute(name, interpreter, image, status, diagnostic, warning, fra)
            case = {"name": name, "model": model, "image": image.name, "imageSha256": sha256(image),
                    "expectStatus": status, "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            report["runtimeCases"].append(case)
            if before and baseline:
                execute(name + "-predecessor", baseline, image, 1, ODD)

    try:
        for model, (word, _) in MODELS.items():
            for mode in ("checked", "masked", "unchecked"):
                source, oracle = arithmetic(model, mode, vectors())
                report["oracles"][f"{model}-{mode}"] = oracle
                fixture(model, "shifts-" + mode, source, checked=mode != "unchecked")
            source, _ = arithmetic(model, "checked", [(-7, 3)])
            fixture(model, "new-wide-shift", source, before=True)
            source, _ = arithmetic(model, "checked", [(-7, 3)], wrong=True)
            fixture(model, "wrong-high-bit", source, 41)
            fixture(model, "transport", transport(model))
            fixture(model, "narrow-controls", narrow(model))
            for count, warning in ((-1, NEGATIVE), (-(1 << (word * 8 - 1)), NEGATIVE),
                                   (64, OVERSIZED), ((1 << (word * 8 - 1)) - 1, OVERSIZED)):
                source, _ = arithmetic(model, "masked", [(-3, count)])
                fixture(model, f"count-{count}-masked", source, warning=warning)
                source, _ = arithmetic(model, "unchecked", [(-3, count)])
                fixture(model, f"count-{count}-unchecked", source, checked=False)
            for label, value, count in (("positive-overflow", 1, 63), ("negative-overflow", MINIMUM, 1)):
                source = prefix(model) + raw("value", value)
                fixture(model, label, source + finish(f" lae value\n loi 8\n loc {count}\n sli 8\n asp 8\n"),
                        1, OVERFLOW)
            source = prefix(model) + raw("minimum", MINIMUM)
            fixture(model, "overflow-before-division-by-zero", source + finish(
                " lae minimum\n loi 8\n loc 1\n sli 8\n zer 8\n dvi 8\n asp 8\n"), 1, OVERFLOW)
            fixture(model, "negation-before-zero-shift", source + finish(
                " lae minimum\n loi 8\n ngi 8\n loc 0\n sli 8\n asp 8\n"), 1, OVERFLOW)
            for width in (0, 1, 6, 16) + ((2,) if word == 4 else ()):
                source = prefix(model) + f"width\n con {width}\n"
                fixture(model, f"invalid-dynamic-width-{width}", source + finish(
                    " zer 16\n loc 0\n loe width\n sli\n asp 16\n"), 1, ODD)
            fixture(model, "invalid-immediate-width-16", prefix(model) + finish(
                " zer 16\n loc 0\n sli 16\n asp 16\n"), 1, ODD)
            source = prefix(model) + raw("value", -3)
            helper = f" pro $marker,0\n loc 7\n ret {word}\n end 0\n"
            load = " lae value\n loi 8\n loc 1\n"
            fixture(model, "fra-shift", source + finish(
                load + f" cal $marker\n sli 8\n lfr {word}\n asp {8 + word}\n", helper), fra=True)
            fixture(model, "fra-positive-control", source + finish(
                load + f" sli 8\n cal $marker\n lfr {word}\n asp {8 + word}\n", helper), fra=False)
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
