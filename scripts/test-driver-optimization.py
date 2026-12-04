#!/usr/bin/env python3
"""Check real ACK optimizer selection, linked EM bytes and guest behavior."""

import argparse
import os
from pathlib import Path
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for model in ("em22", "em44"):
            work = Path(tmp) / model
            work.mkdir()
            check_model(args.staging.resolve(), model, work)


if __name__ == "__main__":
    main()
