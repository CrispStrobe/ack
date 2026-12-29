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

    dec_ok = (
        "      PROGRAM DECINT\n"
        "      INTEGER I, J, K, L, M, P\n"
        "      PARAMETER (P = -2147483648)\n"
        "      DATA J / -2147483648 /\n"
        "      I = -2147483648\n"
        "      K = (-2147483648)\n"
        "      L = +(-2147483648)\n"
        "      M = 2147483647\n"
        "      IF (I.NE.P .OR. J.NE.P .OR. K.NE.P .OR. L.NE.P) STOP 1\n"
        "      IF (M.NE.2147483647) STOP 2\n"
        "      END\n"
    )
    dec_res = translate(frontend, dec_ok)
    dec_expected = [
        "static integer j = (-2147483647L - 1L);",
        "i = (-2147483647L - 1L);",
        "k = (-2147483647L - 1L);",
        "l = (-2147483647L - 1L);",
        "m = 2147483647;",
    ]
    dec_missing = [line for line in dec_expected if line not in dec_res.stdout]
    if dec_res.returncode or dec_missing:
        raise SystemExit(f"incorrect decimal min-int translation, missing {dec_missing}: {dec_res.stderr}")

    dec_refusals = [
        ("I = 2147483648", "integer constant overflow"),
        ("I = +2147483648", "integer constant overflow"),
        ("I = -(2147483648)", "integer constant overflow"),
        ("I = -(-2147483648)", "integer constant overflow"),
        ("I = -2147483649", "integer constant overflow"),
        ("I = 99999999999999999999", "integer constant overflow"),
        ("I = ABS(-2147483648)", "integer constant overflow"),
        ("DATA I / 2147483648 /", "integer constant overflow"),
        ("PARAMETER (K = 2147483648)", "integer constant overflow"),
        ("GOTO 2147483648", "integer constant overflow"),
        ("GOTO 4294967306", "integer constant overflow"),
        ("GOTO 99999999999999999999", "integer constant overflow"),
        ("ASSIGN 4294967306 TO I", "integer constant overflow"),
        ("GOTO 0", "illegal label 0"),
        ("ASSIGN 0 TO I", "illegal label 0"),
        ("DO 0 I = 1, 5", "illegal label 0"),
    ]
    for stmt, error in dec_refusals:
        source = f"      PROGRAM BAD\n      {stmt}\n      END\n"
        result = translate(frontend, source)
        if result.returncode != 1 or error not in result.stderr:
            raise SystemExit(f"unexpected response to {stmt}: {result}")

    print("Fortran 32-bit bit/decimal constants, signed folding and refusals passed")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
