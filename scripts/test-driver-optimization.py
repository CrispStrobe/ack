#!/usr/bin/env python3
"""Check real ACK optimizer selection, linked EM bytes and guest behavior."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


FIXTURES = Path(__file__).resolve().parents[1] / "tests/external-em"


def check_model(staging, model, work):
    env = dict(os.environ, ACKDIR=str(staging))
    ack = staging / "bin/ack"
    interpreter = staging / "lib/ack/em_int"
    sources = [FIXTURES / ("mixed%s.e" % model[2:]), FIXTURES / "mixed_c.c"]
    expected_stdout = (FIXTURES / "mixed.stdout").read_bytes()
    images = {}
    cases = [
        ("default", [], False),
        ("zero", ["-O0"], False),
        ("last-zero", ["-O1", "-O0"], False),
        ("clear-named", ["-Oego", "-O0"], False),
        ("bare", ["-O"], True),
        ("one", ["-O1"], True),
        ("named", ["-Oopt"], True),
        ("last-one", ["-O0", "-O1"], True),
    ]
    for name, flags, optimized in cases:
        image = work / (name + ".out")
        result = subprocess.run([ack, "-v", "-m" + model, *flags, "-.c", *sources, "-o", image],
                                cwd=work, env=env, capture_output=True, check=True, timeout=30)
        stages = [line.split()[0] for line in (result.stdout + result.stderr).splitlines() if line.split()]
        if stages.count(b"opt") != (2 if optimized else 0) or b"asld" not in stages or b"ego" in stages:
            raise ValueError(f"{model} {name}: unexpected driver stages {stages}")
        run = subprocess.run([interpreter, image], cwd=work, env=env, capture_output=True, timeout=15)
        if (run.returncode, run.stdout, run.stderr) != (42, expected_stdout, b""):
            raise ValueError(f"{model} {name}: unexpected guest result {run}")
        payload = image.read_bytes()
        if images.setdefault(optimized, payload) != payload:
            raise ValueError(f"{model} {name}: equivalent driver flags produced different bytes")
    if images[False] == images[True]:
        raise ValueError(f"{model}: fixture no longer distinguishes optimized and default images")

    # The global optimizer is a level-2 stage. Prove that specifying its name
    # independently selects it, using a deliberately unavailable replacement.
    for selector in ("-Oego", "-O2"):
        result = subprocess.run([ack, "-v", "-m" + model, selector, "-Rego=" + str(work / "absent"),
                                 "-.c", *sources, "-o", work / "unexpected.out"],
                                cwd=work, env=env, capture_output=True, timeout=30)
        if result.returncode == 0 or not any(line.startswith(b"ego ") for line in
                                             (result.stdout + result.stderr).splitlines()):
            raise ValueError(f"{model} {selector}: the global optimizer was not selected")
    print(f"{model}: {len(cases)} linked and executed flag cases, two global-optimizer selection controls")


def check_substitutions(decoder, cwd, source, returns, diagnostics):
    counts = re.findall(rb"^inline substitutions:\s*(\d+)$", diagnostics, re.M)
    if len(counts) != 1 or int(counts[0]) != len(returns):
        raise ValueError(f"{source.name}: unexpected inline count: {diagnostics!r}")

    def decode(suffix):
        return subprocess.check_output([decoder, source.stem + suffix], cwd=cwd,
                                       text=True, timeout=15)

    before, after = decode(".m"), decode(".gk")
    for callee, count in returns.items():
        body = re.search(rf"^ pro \${callee},.*?^ end ", before, re.M | re.S)
        if (not body or body[0].count("\n ret 4\n") != count
                or f"\n cal ${callee}\n" not in before):
            raise ValueError(f"{source.name}: unexpected input for {callee}:\n{before}")
    # EGO may rename private procedures, so checking that their old names
    # disappeared alone would give false positives.
    if re.findall(r"^ cal (.+)$", after, re.M) != ["$printf"]:
        raise ValueError(f"{source.name}: expected only printf after EGO:\n{after}")


def check_inlining(staging, work):
    env = dict(os.environ, ACKDIR=str(staging))
    tools = staging / "lib/ack"
    # C lowers several returns to branches to one RET. Use explicit EM to
    # exercise creation of a return label, taking all three exits in a loop.
    cases = [
        ("inline-fallthrough.c", {"increase": 1}),
        ("inline-returns.e", {"choice": 3}),
        ("inline-nested.c", {"identity": 1, "outer": 1, "inner": 1}),
    ]
    for name, returns in cases:
        source = FIXTURES / name
        for level, flags in (("O0", ["-O0"]), ("O4", ["-O4", "-Q"])):
            images = []
            for repeat in range(2):
                cwd = work / f"{name}-{level}-{repeat}"
                cwd.mkdir()
                image = cwd / "program.out"
                # -t preserves the exact intermediates used to build the image.
                build = subprocess.run(
                    [staging / "bin/ack", "-mem44", "-.c", "-t", *flags, source, "-o", image],
                    cwd=cwd, env=env, capture_output=True, timeout=30)
                if build.returncode:
                    raise ValueError(f"{name} -{level}: build failed: {build}")
                if level == "O4":
                    check_substitutions(tools / "em_decode", cwd, source, returns, build.stderr)
                run = subprocess.run([tools / "em_int", image], cwd=cwd, env=env,
                                     capture_output=True, timeout=15)
                if (run.returncode, run.stdout, run.stderr) != (42, b"42\n", b""):
                    raise ValueError(f"{name} -{level}: unexpected guest result {run}")
                images.append(image.read_bytes())
            if images[0] != images[1]:
                raise ValueError(f"{name} -{level}: repeated builds produced different bytes")
        print(f"em44 {name}: inline substitutions at -O4 = {len(returns)}, "
              "-O0 and -O4 both print and return 42 with repeatable image bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for model in ("em22", "em44"):
            work = Path(tmp) / model
            work.mkdir()
            check_model(args.staging.resolve(), model, work)
        check_inlining(args.staging.resolve(), Path(tmp))


if __name__ == "__main__":
    main()
