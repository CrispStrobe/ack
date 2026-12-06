#!/usr/bin/env python3
"""Run full-EM signed right shifts against Python integers on every EM model."""

import argparse
import json
from pathlib import Path
import runpy
import subprocess
import sys

em = runpy.run_path(str(Path(__file__).with_name("em64-values.py")))
MODELS, prefix, finish, raw, sha256 = (em[k] for k in ("MODELS", "prefix", "finish", "raw", "sha256"))
ROUTES = ("plain", "em_opt", "em_opt2")
BAD_WIDTH = "Illegal odd or zero argument"
NEGATIVE = "Shift over negative distance"
OVERSIZED = "Shift over too large distance"


def checked_value(label, width):
    return f" lae {label}\n loi {width}\n cms {width}\n zne *1\n"


def shift_program(model, width, vectors, *, wrong_answer=False):
    """Exercise both opcode forms with a one-word count and a sentinel below the value."""
    word = MODELS[model][0]
    declarations = [f"width\n con {width}\n"]
    body = []
    for index, (value, count) in enumerate(vectors):
        # The checked full interpreter recovers at the nearest legal distance.
        answer = value >> max(0, min(count, width * 8 - 1))
        if wrong_answer:
            answer ^= 1 << (width * 8 - 1)
        declarations.extend((raw(f"v{index}", value, width), raw(f"r{index}", answer, width),
                             raw(f"c{index}", count, word)))
        for shift in (f" loc {count}\n sri {width}\n", f" loe c{index}\n loe width\n sri\n"):
            body.append(f" loc 1234\n lae v{index}\n loi {width}\n" + shift
                        + checked_value(f"r{index}", width) + f" loc 1234\n cmi {word}\n zne *1\n")
    return prefix(model) + "".join(declarations) + finish("".join(body))


def vectors(width):
    bits = width * 8
    minimum = -(1 << (bits - 1))
    pattern = 0x29D3814AC253B7F1 & ~minimum
    values = [(value, count) for value in (pattern, ~pattern) for count in range(bits)]
    values.extend((value, count) for value in (minimum, minimum + 1, -3, -1, 0, 1, ~minimum)
                  for count in (0, 1, bits - 1))
    return values


def source_identity():
    meta = em["source_metadata"](em["ROOT"], excluded_paths=em["BUILD_PRODUCTS"] + ("bdos.img",))
    return {key: value for key, value in meta.items() if key != "files"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline-interpreter", type=Path,
                        help="verify that the predecessor refuses each wide-vector image")
    args = parser.parse_args()
    lib = args.staging.resolve() / "lib/ack"
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("--output must be a fresh directory")
    work = output / "run"
    work.mkdir()
    tools = [lib / name for name in ("em_encode", "em_opt", "em_opt2", "em_decode", "em_ass", "em_int")]
    baseline = args.baseline_interpreter.resolve() if args.baseline_interpreter else None
    if baseline:
        tools.append(baseline)
    report = {"schemaVersion": 1, "status": "running", "sourceCheckout": source_identity(),
              "tools": {str(path): sha256(path) for path in tools}, "checks": [], "runtimeCases": []}

    def run(command, **kwargs):
        return subprocess.run(command, cwd=work, timeout=30, **kwargs)

    def encode(name, source, route):
        path, compact = output / (name + ".e"), output / (name + ".k")
        path.write_text(source)
        run([lib / "em_encode", path, compact], check=True)
        if route != "plain":
            optimized = output / (name + ".m")
            with optimized.open("wb") as stream:
                run([lib / route, compact], stdout=stream, check=True)
            compact = optimized
        return compact

    def execute(name, runner, image, status, diagnostic=None, warning=None):
        messages = work / "int.mess"
        messages.unlink(missing_ok=True)
        result = run([runner, "-n1000000", image], capture_output=True, text=True)
        observed = messages.read_text(errors="replace") if messages.is_file() else ""
        correct = (result.returncode == status and result.stdout == "" and
                   (diagnostic in result.stderr if diagnostic else result.stderr == "") and
                   {w for w in (NEGATIVE, OVERSIZED) if w in observed} == ({warning} if warning else set()))
        report["checks"].append({"name": name, "pass": correct, "status": result.returncode,
                                 "stderr": result.stderr, "messages": observed})
        if not correct:
            raise RuntimeError(f"{name}: got exit {result.returncode}, stdout {result.stdout!r}, "
                               f"stderr {result.stderr!r}, messages {observed!r}")

    def fixture(model, label, source, status=0, diagnostic=None, warning=None, predecessor=False, checked=True):
        for route in ROUTES:
            name = f"{model}-{label}-{route}"
            compact = encode(name, source, route)
            image = output / (name + ".out")
            run([lib / "em_ass", "-sx", "-+t" if checked else "--t", "-o", image, compact], check=True)
            execute(name, lib / "em_int", image, status, diagnostic, warning)
            case = {"name": name, "model": model, "image": image.name, "imageSha256": sha256(image),
                    "expectStatus": status, "expectStdoutHex": "", "expectStderrEmpty": diagnostic is None}
            if diagnostic:
                case["expectStderrIncludes"] = diagnostic
            report["runtimeCases"].append(case)
            if predecessor and baseline:
                execute(name + "-predecessor", baseline, image, 1, BAD_WIDTH)

    try:
        for model, (word, _) in MODELS.items():
            for width in (2, 4, 8):
                if width >= word:
                    fixture(model, f"sri{width}", shift_program(model, width, vectors(width)),
                            predecessor=width == 8)
            fixture(model, "wrong-high-bit", shift_program(model, 8, [(-3, 1)], wrong_answer=True), 41)
            for count, warning in ((-1, NEGATIVE), (64, OVERSIZED)):
                source = shift_program(model, 8, [(-3, count)])
                fixture(model, f"count-{count}-checked", source, warning=warning)
                fixture(model, f"count-{count}-unchecked", source, checked=False)

            # A zero shift still evaluates its width. A literal stack width
            # of zero must stay dynamic; a width of zero has no immediate encoding.
            for width, instruction in ((16, " sri 16\n"), (0, " loc 0\n sri\n"),
                                       (16, " loe width\n sri\n")):
                source = prefix(model) + f"width\n con {width}\n"
                source += finish(" zer 16\n loc 0\n" + instruction + " asp 16\n")
                form = instruction.strip().split()[0]
                fixture(model, f"invalid-{width}-{form}", source, 1, BAD_WIDTH)
            if word == 4:
                fixture(model, "invalid-halfword", prefix(model) + "width\n con 2\n"
                        + finish(" zer 4\n loc 0\n loe width\n sri\n asp 4\n"), 1, BAD_WIDTH)

            for count, warning in ((1, None), (-1, NEGATIVE), (8 * word, OVERSIZED)):
                answer = -3 >> max(0, min(count, 8 * word - 1))
                source = prefix(model) + raw("answer", answer, word)
                source += finish(f" loc -3\n loc {count}\n sri {word}\n" + checked_value("answer", word))
                fixture(model, f"word-literal-{count}", source, warning=warning)
            if model == "em22":
                # Two loads straddling the optimizer's second pseudo batch
                # must preserve distinct addresses. No shift participates.
                source = (prefix(model) + "first\n con 4\n" + " rom 0\n" * 398
                          + "second\n rom 7\n" + finish(" loe second\n loe first\n sbi 2\n loc 3\n bne *1\n"))
                fixture(model, "distinct-batch-labels", source)
            if word == 2:
                # The linked LOC contains the 16-bit sign bit. Folding the
                # positive textual immediate on a wider host produces +16384.
                source = prefix(model) + raw("answer", -16384, word)
                source += finish(" loc 32768\n loc 1\n sri 2\n" + checked_value("answer", word))
                fixture(model, "word-literal-sign-bit", source)
            else:
                # EM44 rejects LDC before reaching SRI. Inspect the compact
                # output to detect changes to that literal or the shift itself.
                expression = " ldc -3\n loc 40\n sri 8\n"
                source = prefix(model) + " pro $_m_a_i_n,0\n" + expression + " ret 8\n end 0\n"
                for route in ROUTES[1:]:
                    name = f"{model}-ldc-{route}"
                    compact = encode(name, source, route)
                    decoded = run([lib / "em_decode", compact], capture_output=True, text=True, check=True)
                    actual = [line.split() for line in decoded.stdout.splitlines()
                              if line.split() and line.split()[0] in ("loc", "ldc", "sri")]
                    correct = actual == [line.split() for line in expression.splitlines()]
                    report["checks"].append({"name": name, "pass": correct, "instructions": actual})
                    if not correct:
                        raise RuntimeError(f"{name}: unexpected optimized expression {actual!r}")
        if any(sha256(path) != report["tools"][str(path)] for path in tools):
            raise RuntimeError("installed tools changed during qualification")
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
