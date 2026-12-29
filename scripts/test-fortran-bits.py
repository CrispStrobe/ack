#!/usr/bin/env python3
"""Check f2c integer bit patterns before the target C compiler sees them."""

from pathlib import Path
import subprocess
import sys
import tempfile


def translate(frontend, source):
    with tempfile.TemporaryDirectory() as tmp:
        return subprocess.run([frontend, "-A"], input=source, cwd=tmp, timeout=10,
                              text=True, capture_output=True)


def check(frontend):
    root = Path(__file__).resolve().parents[1]
    result = translate(frontend, (root / "tests/fortran/bit-constants.f").read_text())
    expected = ["i = 0;", "j = -1073741824;", "k = -1;", "l = (-2147483647L - 1L);",
                "m = -1;", "n = 2147483647;", "if (FALSE_) {"]
    missing = [line for line in expected if line not in result.stdout]
    if result.returncode or missing:
        raise SystemExit(f"incorrect bit constant translation, missing {missing}: {result.stderr}")

    for literal in ["Z'100000000'", "O'40000000000'", "B'1" + "0" * 32 + "'", "16#100000000", "Z''"]:
        source = f"      PROGRAM BAD\n      I={literal}\n      END\n"
        result = translate(frontend, source)
        error = "empty bit constant" if literal == "Z''" else "bit constant exceeds 32 bits"
        if result.returncode != 1 or error not in result.stderr:
            raise SystemExit(f"unexpected response to {literal}: {result}")
    print("Fortran 32-bit bit constants, signed folding and five refusals passed")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
