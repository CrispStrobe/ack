#!/usr/bin/env python3
"""Check em_pc array layout and recovery from invalid subranges."""

from pathlib import Path
import subprocess
import sys
import tempfile


def check(frontend, width):
    limit = (1 << (8 * width - 1)) - 1
    model = f"-Vw{width}.{width}i{width}.{width}l4.{width}p{width}.{width}f8.{width}S{width}.{width}"
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "bounds.p"
        output = source.with_suffix(".k")
        source.write_text(f"""program bounds(output);
type reversed = array[1..0] of integer;
     wide = array[-{limit}..{limit}] of integer;
     large = array[0..{limit}] of integer;
     padded = packed array[1..{limit}] of char;
begin writeln(1) end.
""")
        run = subprocess.run([frontend, model, source, output], capture_output=True,
                             text=True, timeout=10)
        errors = [line.split(": ", 1)[-1] for line in run.stderr.splitlines()
                  if "(warning)" not in line]
        if run.returncode != 1 or errors != [
            "lower bound exceeds upper bound",
            "too many elements in array",
            "array too large",
            "array too large",
        ]:
            raise SystemExit(f"unexpected diagnostics for {model}: {run}")

        output.unlink(missing_ok=True)
        source.write_text(f"""program bounds(output);
type valid = packed array[1..{limit - width + 1}] of char;
begin writeln(1) end.
""")
        run = subprocess.run([frontend, model, source, output], capture_output=True,
                             text=True, timeout=10)
        if run.returncode or not output.is_file() or not output.stat().st_size:
            raise SystemExit(f"valid array rejected for {model}: {run}")


if __name__ == "__main__":
    for width in (2, 4):
        check(Path(sys.argv[1]).resolve(), width)
    print("Pascal array bounds and error recovery passed for EM22 and EM44")
