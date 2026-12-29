#!/usr/bin/env python3
"""Compare BASIC literal encodings and require diagnostics for oversized patterns."""

from pathlib import Path
import subprocess
import sys
import tempfile


def check(frontend):
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "main.bas"
        output = Path(tmp) / "main.em"

        def compile_literal(literal, reject=False):
            source.write_text(f"10 PRINT {literal}\n20 END\n")
            output.unlink(missing_ok=True)
            result = subprocess.run([frontend, source.name, output.name, source.name],
                                    cwd=tmp, capture_output=True, timeout=10)
            if reject:
                if result.returncode != 1 or b"integer constant exceeds 32 bits" not in result.stderr:
                    raise SystemExit(f"expected overflow for {literal}: {result}")
                return
            if result.returncode or not output.is_file() or not output.stat().st_size:
                raise SystemExit(f"translation failed for {literal}: {result}")
            return output.read_bytes()

        values = set()
        for group in [("127", "&H7f", "&O177"), ("&H80000000", "&O20000000000"),
                      ("&H0000FFFFFFFF", "&O37777777777")]:
            outputs = {compile_literal(literal) for literal in group}
            if len(outputs) != 1 or values.intersection(outputs):
                raise SystemExit(f"incorrect integer encoding for {group}")
            values.update(outputs)
        # Large decimals follow the existing floating-point path.
        compile_literal("99999999999999999999")
        for literal in ["&H100000000", "&O40000000000", "&H" + "F" * 40]:
            compile_literal(literal, reject=True)
    print("BASIC decimal, hexadecimal and octal controls passed")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
