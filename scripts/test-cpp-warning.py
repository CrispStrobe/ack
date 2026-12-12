#!/usr/bin/env python3
"""Exercise #warning through cpp.ansi or a staged ACK driver."""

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
            # cpp.ansi diagnostics use stderr. The driver's own LIB warning
            # and "Pre-processor failed" status are on stdout.
            diagnostics = run.stderr.splitlines()
            if target:
                obj = work / ("probe.k" if target == "em44" else "probe.o")
                output_ok = not obj.exists() if status else obj.is_file() and obj.stat().st_size > 0
            else:
                output_ok = PROGRAM in run.stdout and "#warning" not in run.stdout
            if run.returncode != status or diagnostics != expected or not output_ok:
                failures.append(f"{target or 'cpp.ansi'} {name}: {run}, output_ok={output_ok}")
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
        targets = ("em44", "eater65c02", "linux386", "cpm")
        env = dict(os.environ, ACKDIR=str(staging))
        failures = []
        for target in targets:
            failures.extend(check(staging / "bin/ack", target, env))
        scope = ", ".join(targets)
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"#warning: {len(CASES)} cases passed per tool/target ({scope})")


if __name__ == "__main__":
    main()
