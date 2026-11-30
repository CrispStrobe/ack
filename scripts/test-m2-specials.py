#!/usr/bin/env python3
"""Check Modula-2 diagnostics after shared floating-constant changes.

These checks stop at EM output. They qualify frontend recovery and diagnostics,
not Modula-2 target arithmetic or runtime IEEE behavior.
"""

import argparse
import os
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path, default=ROOT / ".obj/staging/bin/ack")
    parser.add_argument("--platform", default="linux386", choices=("linux386", "linux68k"))
    args = parser.parse_args()
    ack = args.ack.resolve()
    output = ROOT / ".obj/c-runtime/m2-constants" / args.platform
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(ack.parent.parent), TMPDIR=str(output))
    cases = (
        ("finite", "(1.0 - 1.0) = -0.0", True, None),
        ("divzero", "1.0 / 0.0", False, "division by 0.0"),
        ("invalid", "0.0 / 0.0", False, "invalid floating point operation"),
        ("infinities", "1.0E5000 - 1.0E5000", False, "invalid floating point operation"),
        ("nancompare", "(1.0E5000 - 1.0E5000) > 0.0", False, "invalid floating point operation"),
        ("conversion", "TRUNC(1.0E5000)", False,
         "cannot convert non-finite real constant to integer"),
    )
    for name, expression, accepted, diagnostic in cases:
        source = output / (name + ".mod")
        destination = output / (name + ".e")
        source.write_text("MODULE " + name + ";\nCONST value = " + expression
                          + ";\nEND " + name + ".\n")
        if destination.exists():
            destination.unlink()
        result = subprocess.run(
            [str(ack), "-m" + args.platform, "-c.e", "-o", str(destination), str(source)],
            cwd=output, env=env, text=True, capture_output=True, timeout=60)
        (output / (name + ".log")).write_text(result.stdout + result.stderr)
        crashed = (result.returncode < 0 or "died with signal" in result.stderr
                   or "segmentation fault" in result.stderr.lower())
        if crashed or (result.returncode == 0) != accepted:
            raise RuntimeError(name + ": unexpected compiler result\n" + result.stderr)
        if diagnostic and diagnostic not in result.stderr:
            raise RuntimeError(name + ": missing diagnostic " + diagnostic + "\n" + result.stderr)
        if accepted and (not destination.exists() or not destination.stat().st_size):
            raise RuntimeError(name + ": no EM output")
    print("Modula-2 special-value recovery: six frontend checks passed on " + args.platform)


if __name__ == "__main__":
    main()
