#!/usr/bin/env python3
"""Check sparse EGO tables and reject truncated or unmatched definitions.

Build util/ego/share/+makecldef and util/ego/ra/+makeitems before running.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile


def test(tool, work, row, expected, default):
    header = work / "em_mnem.h"
    table = work / "table.src"
    mnemonics = "#define op_aar 1\n#define op_loc 2\n#define op_zrl 3"

    def run(entries, definitions=mnemonics, error=None):
        header.write_text(definitions)
        table.write_text(entries)
        result = subprocess.run([tool, header, table], capture_output=True, text=True, timeout=5)
        if error is None and result.returncode == 0:
            return result.stdout.splitlines()
        if error and result.returncode > 0 and error in result.stderr:
            return
        raise RuntimeError(f"{tool} {definitions!r} {entries!r}: "
                           f"got {result.returncode} {result.stderr!r}")

    for suffix in ("", "\n"):
        rows = run(row + suffix, mnemonics + suffix)[-4:-1]
        if len(rows) != 3 or default not in rows[0] or expected not in rows[1] or default not in rows[2]:
            raise RuntimeError(f"incorrect sparse mapping: {rows}")
    if not all(default in line for line in run("")[-4:-1]):
        raise RuntimeError("incorrect empty table")
    run(row, mnemonics + "\n#define op_add", "bad mnemonic")
    run(row.rsplit(" ", 1)[0], error="bad ")
    run(row + "\nop_zrl", error="bad ")
    run(row.replace("op_loc", "op_bad"), error="unmatched ")
    run(row + "\n" + row, error="unmatched ")
    print(f"{tool} passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", type=Path, default=Path(".obj"))
    args = parser.parse_args()
    ego = args.obj.resolve() / "util/ego"
    with tempfile.TemporaryDirectory() as work:
        test(ego / "share/+makecldef/makecldef", Path(work), "op_loc 8 1", "CLASS8,\tCLASS1", "NOCLASS")
        test(ego / "ra/+makeitems/makeitems", Path(work), "op_loc CONST 4", "CONST,4", "NO_ITEM")


if __name__ == "__main__":
    main()
