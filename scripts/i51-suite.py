#!/usr/bin/env python3
"""Run ACK's plat test sets on an 8051 platform, on CrispStrobe/emu8051-stc.

The plat test suite (tests/plat/build.py) needs a runner inside the build;
emu8051-stc is an external, pinned dependency, so this script drives the
same tests from outside: each test is compiled with the staged ack for the
platform, run with emu8051-run, and must print @@FINISHED with no @@FAIL.
The UART output ends with the platform's status byte (see plat/stc12).

    i51-suite.py --staging <ack prefix> --emu8051-run <runner> [--plat stc12]
                 [--part 0] [--sets core,bugs,m2] [--skip name,...]
"""
import argparse
import ast
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def test_sets(root):
    """allsets from tests/plat/build.py, without importing the build."""
    text = (root / "tests/plat/build.py").read_text()
    m = re.search(r"^allsets = (\{.*?^\})", text, re.S | re.M)
    return ast.literal_eval(m.group(1))


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--part", default="0", help="emu8051-stc part id")
    p.add_argument("--sets", default="core,bugs,m2,floats")
    p.add_argument("--skip", default="", help="comma-separated test names")
    p.add_argument("--cycles", default="200000000")
    p.add_argument("--extra", default="mach/i51/tests",
                   help="directory of further C tests for the platform (set 'i51')")
    p.add_argument("--no-mem", default="",
                   help="tests expected not to fit the part: data/stack (0xED) or "
                        "code (larger than flash); any other such test is a failure")
    args = p.parse_args()
    staging = args.staging.resolve()
    ack = staging / "bin" / "ack"
    runner = args.emu8051_run.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    lib = root / "tests/plat/lib"
    skip = set(filter(None, args.skip.split(",")))
    nomem = set(filter(None, args.no_mem.split(",")))

    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        subprocess.run([str(ack), f"-m{args.plat}", "-O", "-c", "-o", "test.o",
                        str(lib / "test.c")], cwd=tmp, env=env, check=True)
        sets = dict(test_sets(root))
        extra = root / args.extra
        if extra.is_dir():
            sets["i51"] = [str(f.relative_to(root)) + ",c,.c" for f in sorted(extra.glob("*.c"))]
        for set_name in args.sets.split(",") + (["i51"] if "i51" in sets else []):
            for entry in sets[set_name]:
                path, lang, *flags = entry.split(",")
                flags = flags[:-1]
                name = f"{set_name}/{Path(path).name}"
                if Path(path).name in skip or name in skip:
                    results[name] = "skipped"
                    continue
                image = tmp / (Path(path).name + ".ihx")
                src = root / entry if (root / entry).exists() else root / path
                # a test may ask for linker flags: "i51-suite flags: -fp"
                m = re.search(r"i51-suite flags:([^\n*]*)", src.read_text(errors="replace"))
                if m:
                    flags = flags + m.group(1).split()
                cc = subprocess.run([str(ack), f"-m{args.plat}", "-O", *flags, f"-I{lib}",
                                     f"-.{lang}", "-o", str(image), str(src),
                                     str(tmp / "test.o")],
                                    cwd=tmp, env=env, capture_output=True, text=True)
                if cc.returncode != 0:
                    msg = (cc.stdout + cc.stderr).strip().splitlines()[-1]
                    if "the limit is" in msg:  # aslod -l: larger than the part's flash
                        results[name] = ("no-mem (expected)" if Path(path).name in nomem
                                         or name in nomem else "fail: too large: " + msg)
                    else:
                        results[name] = "build-failed: " + msg
                    continue
                run = subprocess.run([str(runner), "-p", args.part, "-n", args.cycles, str(image)],
                                     stdin=subprocess.DEVNULL, capture_output=True, timeout=600)
                out = run.stdout
                text = out[:-1].decode("latin-1") if out else ""
                status = out[-1] if out else None
                if run.returncode != 0:
                    results[name] = "timeout"
                elif status == 0xED:  # at reset, or a stack/heap overflow later
                    results[name] = ("no-mem (expected)" if Path(path).name in nomem
                                     or name in nomem else "fail: no-mem")
                elif "@@FAIL" in text:
                    results[name] = "fail: " + " ".join(re.findall(r"@@FAIL[^\n]*", text))
                elif "@@FINISHED" in text and status == 0:
                    results[name] = "pass"
                else:
                    results[name] = f"fail: status {status:#04x}" if status is not None else "fail: no output"

    width = max(len(n) for n in results)
    for name, result in results.items():
        print(f"{name:{width}}  {result}")
    passed = sum(r == "pass" for r in results.values())
    expected = sum(r == "no-mem (expected)" for r in results.values())
    ran = sum(r != "skipped" for r in results.values()) - expected
    print(f"{passed}/{ran} passed"
          + (f", {expected} too large for the part (expected)" if expected else "")
          + (f", {len(results) - ran - expected} skipped" if len(results) - ran - expected else ""))
    return 0 if passed == ran else 1


if __name__ == "__main__":
    sys.exit(main())
