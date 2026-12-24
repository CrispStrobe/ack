#!/usr/bin/env python3
"""Check that ACK keeps each access to a volatile global.

    test-volatile.py --staging .obj/staging [--platform linux386 ...]

No program can see the difference without an interrupt, so this counts how
often the assembly code of a function mentions the variable.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

PLATFORMS = ["linux386", "linux68k", "linuxarm"]
SOURCE = """
volatile int flag;
int other;
int stored(void) { flag = 0; while (flag == 0) ; return flag; }
int waits(void) { while (!flag) ; return other; }
int twice(void) { int a = flag; int b = flag; return a * 10 + b; }
int copied(int n) { int b; flag = n; b = flag + flag; return b + n; }
int adds(void) { flag = 5; flag += 2; return flag; }
int stores(void) { flag = 1; flag = 1; flag = 2; return 3; }
int moved(void) { int a; flag = other; a = flag; other = 7; return a + flag; }
int sum(int n) { int i, s = 0; for (i = 0; i < n; i++) s += flag; return s + flag; }
static int get(void) { return flag; }
int inlined(void) { flag = 3; return get() + get(); }
void unused(void) { flag; flag; }
"""
# the least number of times that the function mentions the variable
EXPECTED = {"stored": 3, "waits": 1, "twice": 2, "copied": 3, "adds": 3, "stores": 3,
            "moved": 3, "sum": 2, "unused": 2}


def functions(text):
    """Split assembly code at the labels of the C functions."""
    found, name = {}, None
    for line in text.splitlines():
        label = re.match(r"_(\w+):", line)
        if label:
            name = label.group(1)
            found[name] = []
        elif name:
            found[name].append(line)
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--platform", action="append")
    args = parser.parse_args()
    staging = args.staging.resolve()
    failures = checks = 0
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary) / "volatile.c"
        source.write_text(SOURCE)
        environment = os.environ | {"ACKDIR": str(staging), "TMPDIR": temporary}
        for platform in args.platform or PLATFORMS:
            for level in range(5):
                output = Path(temporary) / f"{platform}-{level}.s"
                subprocess.run([staging / "bin/ack", f"-m{platform}", f"-O{level}",
                                "-c.s", "-o", output, source],
                               check=True, cwd=temporary, env=environment)
                code = functions(output.read_text())
                for name, least in EXPECTED.items():
                    lines = code.get(name, [])
                    count = sum(bool(re.search(r"\b_flag\b", line))
                                and not re.match(r"\s*\.", line) for line in lines)
                    checks += 1
                    if count < least:
                        failures += 1
                        print(f"FAIL {platform} -O{level} {name}: {count} of {least} accesses\n  "
                              + "\n  ".join(lines))
                # get() itself counts if it is not put in line
                lines = code.get("inlined", [])
                count = sum("_flag" in line or re.search(r"\b_?get\b", line) is not None
                            or re.search(r"(BAL\.L|call|jsr|bsr)\b", line) is not None
                            for line in lines)
                checks += 1
                if count < 3:
                    failures += 1
                    print(f"FAIL {platform} -O{level} inlined: {count} of 3 accesses\n  "
                          + "\n  ".join(lines))
    print(f"{checks} checks, {failures} failures")
    return failures != 0


if __name__ == "__main__":
    sys.exit(main())
