#!/usr/bin/env python3
"""Exercise #warning and #if through cpp.ansi or a staged ACK driver."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


PROGRAM = "int main(void) { return 42; }\n"
ACTIVE = "#warning board default chosen\n"
WARNING = '"probe.c", line 1: (warning) board default chosen'
# Keep #error's existing spacing, including the blank from the directive.
ERROR = "user error:  board missing"
EM_TARGETS = ("em22", "em24", "em44", "emvm")
CASES = [
    ("plain", "", 0, []),
    ("active", ACTIVE, 0, [WARNING]),
    ("inactive", "#if 0\n" + ACTIVE + "#endif\n", 0, []),
    ("nested", "#if 1\n#else\n#if 1\n" + ACTIVE + "#endif\n#endif\n", 0, []),
    ("header", '#include "board.h"\n' + ACTIVE, 0,
     ['"./board.h", line 2: (warning) from header', '"probe.c", line 2: (warning) board default chosen']),
    ("error", "#error board missing\n", 1, ['"probe.c", line 1: ' + ERROR]),
    ("following", ACTIVE + "#error board missing\n", 1, [WARNING, '"probe.c", line 2: ' + ERROR]),
    ("unknown", "#warnign typo\n", 1, ['"probe.c", line 1: warnign: unknown control']),
    ("literal", "#define VALUE 7\n#warning VALUE %s 100%\n", 0,
     ['"probe.c", line 2: (warning) VALUE %s 100%']),
    ("continued", "#warning board \\\ndefault chosen\n#error board missing\n", 1,
     [WARNING, '"probe.c", line 3: ' + ERROR]),
]

# Use the result in another arithmetic operation to expose an incorrect
# unsigned type even when the immediate value is the expected zero or one.
CONDITIONS = [
    ("shift-left", "(1 << 2U) - 5 < 0"),
    ("shift-right", "(-8 >> 1U) == -4"),
    ("shift-unsigned", "(1U >> 0) - 2 > 0"),
    ("relational", "(-1 < 0U) - 1 < 0"),
    ("inclusive", "(1U >= 0) - 2 < 0"),
    ("equal", "(1U == 1) - 2 < 0"),
    ("unequal", "(0 != 1U) - 2 < 0"),
    ("not", "(!0U) - 2 < 0"),
    ("and", "(1U && 1) - 2 < 0"),
    ("or", "(0 || 1U) - 2 < 0"),
    ("conditional-true", "(1 ? -1 : 0U) > 0"),
    ("conditional-false", "(0 ? 0U : -1) > 0"),
    ("conditional-test", "(1U ? -1 : 0) < 0"),
]
CASES.append(("expression-types", "".join(
    f"#if !({condition})\n#error {name}\n#endif\n" for name, condition in CONDITIONS
), 0, []))


def check(tool, target, env):
    cmd = [tool, "-m" + target, "-ansi", "-c"] if target else [tool]
    failures = []
    for name, prefix, status, expected in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "probe.c").write_text(prefix + PROGRAM)
            (work / "board.h").write_text("\n#warning from header\n")
            run = subprocess.run([*cmd, "probe.c"], cwd=work, env=env,
                                 capture_output=True, text=True, timeout=30)
            # The driver writes its own diagnostics to stdout. A successful
            # EM compilation must only carry the requested cpp warnings.
            diagnostics = run.stderr.splitlines()
            if target:
                obj = work / ("probe.k" if target in EM_TARGETS else "probe.o")
                output_ok = not obj.exists() if status else obj.is_file() and obj.stat().st_size > 0
            else:
                output_ok = PROGRAM in run.stdout and "#warning" not in run.stdout
            if target in EM_TARGETS and status == 0 and run.stdout:
                failures.append(f"{target} {name}: unexpected driver output {run.stdout!r}")
            if run.returncode != status or diagnostics != expected or not output_ok:
                failures.append(f"{target or 'cpp.ansi'} {name}: {run}, output_ok={output_ok}")
    return failures


def check_ansi_link(tool, target, env):
    """Both flag choices select the same C startup and libc on EM."""
    failures = []
    for flags in ([], ["-O6"]):
        images = []
        for ansi in ([], ["-ansi"]):
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                (work / "probe.c").write_text(PROGRAM)
                cmd = [tool, "-m" + target, *ansi, *flags, "-o", "probe.out", "probe.c"]
                run = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=30)
                if run.returncode or run.stdout or run.stderr:
                    failures.append(f"{target} C link: {run}")
                images.append((work / "probe.out").read_bytes() if not run.returncode else b"")
        if not images[0] or images[0] != images[1]:
            failures.append(f"{target} {flags}: missing or different C images with -ansi")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--cpp", type=Path, help="standalone preprocessor")
    group.add_argument("--staging", type=Path, help="ACK installation prefix")
    args = parser.parse_args()
    if args.cpp:
        failures = check(args.cpp.resolve(), None, os.environ)
        scope = "cpp.ansi"
    else:
        staging = args.staging.resolve()
        targets = (*EM_TARGETS, "eater65c02", "linux386", "cpm")
        env = dict(os.environ, ACKDIR=str(staging))
        failures = []
        for target in targets:
            failures.extend(check(staging / "bin/ack", target, env))
        for target in EM_TARGETS:
            failures.extend(check_ansi_link(staging / "bin/ack", target, env))
        scope = ", ".join(targets)
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"cpp: {len(CASES)} cases including {len(CONDITIONS)} #if checks passed ({scope})")


if __name__ == "__main__":
    main()
