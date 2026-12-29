#!/usr/bin/env python3
"""Check f2c integer values and statement labels before target compilation."""

from pathlib import Path
import subprocess
import sys
import tempfile


FIXTURES = Path(__file__).resolve().parents[1] / "tests/fortran"


def translate(frontend, source):
    with tempfile.TemporaryDirectory() as tmp:
        return subprocess.run([frontend, "-A"], input=source, cwd=tmp, timeout=10,
                              text=True, capture_output=True)


def check_fixture(frontend, name, expected):
    result = translate(frontend, (FIXTURES / name).read_text())
    missing = [line for line in expected if line not in result.stdout]
    if result.returncode or missing:
        raise SystemExit(f"incorrect {name} translation, missing {missing}: {result.stderr}")


def refusals():
    for literal in ["Z'100000000'", "O'40000000000'", "B'1" + "0" * 32 + "'", "16#100000000"]:
        yield f"I={literal}", "bit constant exceeds 32 bits"
    yield "I=Z''", "empty bit constant"
    for literal in ["2147483648", "+2147483648", "-2147483649", "18446744073709551617",
                    "-2147483648**0", "-(2147483648)", "99999999999999999999"]:
        yield f"I={literal}", "decimal integer exceeds signed 32-bit range"
    for statement in ["DATA I /2147483648/", "PARAMETER (K=2147483648)"]:
        yield statement, "decimal integer exceeds signed 32-bit range"
    yield "I=1-2147483648", "syntax error"
    yield "I=-(-2147483648)", "integer negation exceeds signed 32-bit range"
    yield "I=ABS(-2147483648)", "integer abs exceeds signed 32-bit range"
    yield "I=(-2147483648)/(-1)", "integer negation exceeds signed 32-bit range"
    yield "I=1/0", "attempted division by zero"
    yield "I=MOD(1,0)", "attempted division by zero"
    for statement in ["GOTO 0", "ASSIGN 0 TO I", "DO 0 I=1,2", "GOTO 100000",
                      "GOTO 4294967297", "ASSIGN 18446744073709551617 TO I",
                      "GOTO 2147483648", "GOTO 99999999999999999999", "ASSIGN 4294967306 TO I",
                      "GOTO (0,1),I", "IF (I) 0,1,1"]:
        yield statement, "statement label must be between 1 and 99999"
    yield "READ(5,*,END=0) I", "bad end= clause"
    yield "WRITE(6,*,ERR=100001) I", "bad err= clause"
    yield "PRINT 100001,I", "bad format descriptor"
    for prefix in ["I=", "I=16#"]:
        yield prefix + "9" * 60 + ("\n     &" + "9" * 60) * 5, "numeric token too long"


def check(frontend):
    check_fixture(frontend, "bit-constants.f", [
        "i = 0;", "j = -1073741824;", "k = -1;", "l = (-2147483647L - 1L);",
        "m = -1;", "n = 2147483647;", "if (FALSE_) {"])
    check_fixture(frontend, "decimal-constants.f", [
        "i = (-2147483647L - 1L);", "j = 2147483647;", "k = (-2147483647L - 1L);",
        "l = -1073741824;", "n = -4;", "goto L99999;"])
    cases = list(refusals())
    for statement, error in cases:
        # Label 1 exposes a wrapped reference that would otherwise be undefined.
        source = f"      PROGRAM BAD\n      {statement}\n    1 CONTINUE\n      END\n"
        result = translate(frontend, source)
        if result.returncode != 1 or error not in result.stderr:
            raise SystemExit(f"unexpected response to {statement}: {result}")
    print(f"Fortran integer constants, statement labels and {len(cases)} refusals passed")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
