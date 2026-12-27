#!/usr/bin/env python3
"""Check real ACK optimizer selection, linked EM bytes and guest behavior."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


FIXTURES = Path(__file__).resolve().parents[1] / "tests/external-em"


def check_option_widths(staging):
    ack = staging / "bin/ack"
    env = dict(os.environ, ACKDIR=str(staging))
    # --version comes after the flags so these checks exercise the driver
    # parser without involving a target optimizer or producing an output.
    valid = [
        ["-O"], ["-O0"], ["-Oopt,ego"], ["-O2147483647"],
        ["-v2147483647"], ["-v-2147483648"], ["-v2147483646", "-v"],
        ["-v-2147483647", "-v-1"],
    ]
    for flags in valid:
        result = subprocess.run([ack, *flags, "--version"], env=env, capture_output=True,
                                timeout=15)
        if result.returncode or not result.stdout.startswith(b"ack (") or result.stderr:
            raise ValueError(f"{flags}: valid invocation failed: {result}")
    rejected = [
        (["-O2147483648"], b"-O numeric value out of range"),
        (["-O-2147483649"], b"-O numeric value out of range"),
        (["-O999999999999999999999999"], b"-O numeric value out of range"),
        (["-v2147483648"], b"-v numeric value out of range"),
        (["-v-2147483649"], b"-v numeric value out of range"),
        (["-v999999999999999999999999"], b"-v numeric value out of range"),
        (["-v2147483647", "-v"], b"-v total out of range"),
        (["-v1", "-v2147483647"], b"-v total out of range"),
        (["-v-2147483648", "-v-1"], b"-v total out of range"),
    ]
    for flags, diagnostic in rejected:
        result = subprocess.run([ack, *flags, "--version"], env=env, capture_output=True,
                                timeout=15)
        lines = (result.stdout + result.stderr).splitlines()
        if not result.returncode or len(lines) != 1 or not lines[0].endswith(b": " + diagnostic):
            raise ValueError(f"{flags}: expected {diagnostic!r}: {result}")
    print(f"driver options: {len(valid)} valid forms and {len(rejected)} range refusals")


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
    # Exercise SDK paths in equivalent builds so that the byte comparison
    # covers include flags, conditional startup files and ordinary libraries.
    aliases = {"zero": "SDK copy", "one": "SDK (copy)"}
    for name, flags, optimized in cases:
        root = staging
        if os.name == "posix" and name in aliases:
            root = work / aliases[name]
            root.symlink_to(staging, target_is_directory=True)
        image = work / (name + ".out")
        result = subprocess.run([root / "bin/ack", "-v", "-m" + model, *flags, "-.c", *sources, "-o", image],
                                cwd=work, env=dict(env, ACKDIR=str(root)), capture_output=True, check=True, timeout=30)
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


def check_descriptor_levels(staging, work):
    descriptor = work / "driver-fe"
    original = (staging / "share/ack/descr/fe").read_text()
    marker = "\toptimizer 2\n"
    if original.count(marker) != 1:
        raise ValueError("the frontend descriptor no longer has one level-2 optimizer")

    def build(declared, selected):
        descriptor.write_text(original.replace(marker, f"\toptimizer {declared}\n"))
        return subprocess.run(
            [staging / "bin/ack", "-v", "-mem44", f"-O{selected}",
             "-Rego=" + str(work / "absent"), FIXTURES / "inline-fallthrough.c",
             "-o", work / "descriptor.out"],
            cwd=work, env=dict(os.environ, ACKDIR=str(staging), ACKFE=str(descriptor)),
            capture_output=True, timeout=30,
        )

    for selected, should_run in ((65535, False), (65536, True)):
        result = build("65536", selected)
        stages = (result.stdout + result.stderr).splitlines()
        ran_ego = any(line.startswith(b"ego ") for line in stages)
        if bool(result.returncode) != should_run or ran_ego != should_run:
            raise ValueError(f"descriptor optimizer 65536 at -O{selected}: {result}")
    for declared in ("2147483648", "-2147483649", "999999999999999999999999"):
        result = build(declared, 2)
        output = result.stdout + result.stderr
        if not result.returncode or b"optimizer level out of range" not in output:
            raise ValueError(f"descriptor optimizer {declared}: {result}")
    print("driver descriptor: high level selected at its threshold and three range refusals")


def check_priorities(staging, work):
    ack = staging / "bin/ack"
    env = dict(os.environ, ACKDIR=str(staging))
    source = FIXTURES / "inline-fallthrough.c"
    image = work / "priority.out"
    descriptor = work / "priority-fe"
    original = (staging / "share/ack/descr/fe").read_text()
    marker = "name opt\n"
    if original.count(marker) != 1:
        raise ValueError("the frontend descriptor no longer has one opt phase")

    def build(flags, declared=None):
        build_env = env
        if declared is not None:
            descriptor.write_text(original.replace(marker, marker + f"\tpriority {declared}\n"))
            build_env = dict(env, ACKFE=str(descriptor))
        return subprocess.run([ack, "-v", "-mem44", *flags, source, "-o", image],
                              cwd=work, env=build_env, capture_output=True, timeout=30)

    cells = [
        (["-O0", "-Ropt:65536"], None, {b"opt"}),
        (["-O1", "-Ropt:-2147483648"], None, set()),
        (["-O4", "-Ropt:2147483647", "-Rego:2147483647"], None, {b"opt", b"ego"}),
        (["-O0"], "65536", {b"opt"}),
    ]
    for flags, declared, expected in cells:
        result = build(flags, declared)
        stages = {line.split()[0] for line in (result.stdout + result.stderr).splitlines()
                  if line.split()}
        if result.returncode or (stages & {b"opt", b"ego"}) != expected:
            raise ValueError(f"{flags} descriptor priority {declared}: unexpected driver stages {result}")
        run = subprocess.run([staging / "lib/ack/em_int", image], cwd=work, env=env,
                             capture_output=True, timeout=15)
        if (run.returncode, run.stdout, run.stderr) != (42, b"42\n", b""):
            raise ValueError(f"{flags} descriptor priority {declared}: unexpected guest result {run}")
    for value in ("2147483648", "-2147483649", "999999999999999999999999"):
        for flags, declared in ((["-Ropt:" + value], None), ([], value)):
            result = build(flags, declared)
            if not result.returncode or b"priority out of range" not in result.stdout + result.stderr:
                raise ValueError(f"{flags} descriptor priority {declared}: {result}")
    print("driver priorities: four live paths and six range refusals")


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
        optimized_image = None
        for level, flags in (("O0", ["-O0"]), ("O4", ["-O4", "-Q"]),
                             ("O65536", ["-O65536", "-Q"])):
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
                if level != "O0":
                    check_substitutions(tools / "em_decode", cwd, source, returns, build.stderr)
                run = subprocess.run([tools / "em_int", image], cwd=cwd, env=env,
                                     capture_output=True, timeout=15)
                if (run.returncode, run.stdout, run.stderr) != (42, b"42\n", b""):
                    raise ValueError(f"{name} -{level}: unexpected guest result {run}")
                images.append(image.read_bytes())
            if images[0] != images[1]:
                raise ValueError(f"{name} -{level}: repeated builds produced different bytes")
            if level == "O4":
                optimized_image = images[0]
            elif level == "O65536" and images[0] != optimized_image:
                raise ValueError(f"{name}: -O65536 differs from -O4")
        print(f"em44 {name}: -O4 and -O65536 agree on {len(returns)} inline substitutions, "
              "and all three levels print and return 42 with repeatable image bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    args = parser.parse_args()
    check_option_widths(args.staging.resolve())
    with tempfile.TemporaryDirectory() as tmp:
        for model in ("em22", "em44"):
            work = Path(tmp) / model
            work.mkdir()
            check_model(args.staging.resolve(), model, work)
        check_inlining(args.staging.resolve(), Path(tmp))
        check_descriptor_levels(args.staging.resolve(), Path(tmp))
        check_priorities(args.staging.resolve(), Path(tmp))


if __name__ == "__main__":
    main()
