#!/usr/bin/env python3
"""Check Clang warning counts in f2c sources and grammar actions against reviewed limits."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

ROOT = Path("lang/fortran/comp")
BASELINE = ROOT / "warnings.json"


def measure(database):
    if not shutil.which("clang"):
        sys.exit("Clang is required for the f2c warning baseline")
    counts = {}
    for entry in json.loads(database.read_text()):
        path = Path(entry["file"])
        grammar = path.name == "gram.c" and path.parent.name == "+grammar"
        if "/+f2c/" not in entry["command"] or (path.parent != ROOT and not grammar):
            continue
        name = "gram.y" if grammar else path.name
        if name in counts or Path(entry["directory"]).resolve() != Path.cwd():
            raise ValueError(f"duplicate or foreign command for {path}")
        args = shlex.split(entry["command"])
        index = args.index("-o")
        del args[index:index + 2]
        args.remove("-c")
        cmd = ["clang", "-fsyntax-only", "-fno-color-diagnostics", *args[1:]]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode:
            sys.exit(result.stderr)
        if grammar:
            # Bison maps hand-written actions back to the assembled gram.y.
            # Ignore diagnostics originating in the generated parser skeleton.
            counts[name] = Counter(re.findall(
                r"^.*\bgram\.y:\d+:.*?warning: .*?\[(-Wimplicit-function-declaration)\]$",
                result.stderr, re.M))
            continue
        # Exclude SDK and generated headers. Count warnings from shared
        # hand-written headers for each translation unit that includes them.
        # Clang versions differ on whether a missing value in a return
        # statement has its own diagnostic group.
        diagnostics = result.stderr.replace("[-Wreturn-mismatch]", "[-Wreturn-type]")
        counts[name] = Counter(re.findall(
            r"^lang/fortran/comp/.*?: warning: .*?\[(-W[^]]+)\]$", diagnostics, re.M))
    if not {"error.c", "gram.y"} <= counts.keys() or not any(counts.values()):
        sys.exit("missing f2c commands or no Clang warning diagnostics")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path(".obj/compile_commands.json"))
    parser.add_argument("--write-baseline", action="store_true")
    args = parser.parse_args()
    actual = measure(args.database)
    if args.write_baseline:
        BASELINE.write_text(json.dumps(actual, indent=2, sort_keys=True) + "\n")
        return
    limits = json.loads(BASELINE.read_text())
    if actual.keys() != limits.keys():
        sys.exit(f"f2c source set changed: {sorted(actual.keys() ^ limits.keys())}")
    failed = False
    for name, counts in actual.items():
        for warning, number in counts.items():
            limit = limits[name].get(warning, 0)
            if number > limit:
                print(f"{name} {warning}: {number} exceeds {limit}")
                failed = True
    print(f"Checked {len(actual)} f2c translation units")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
