#!/usr/bin/env python3
"""Width-aware diagnostic pointer slots (Phase A) on the real dump routines.

Builds ``diagnostic-slots.c`` against the real ``util/int`` library and drives
the actual ``std_all``/``gdad_all``/``hpd_all`` views with exact-size backing
arrays:

* 2/2, 2/4, 4/4 (admitted models) and 4/8 (not admitted by ``read.c``; the
  fixture only proves that the *display* has no two-or-four-byte assumption).
* One tagged pointer slot per segment must print the full little-endian value
  decoded independently in Python; a wider model must not show the low half.
* The last word of the heap and a shortened ``FRASize`` are only part of a
  slot and must fall back to the byte view, and the raw stack view must not
  invent pointers.
* ``fra-unbacked``: ``FRASize`` larger than ``FRALimit`` (a guest word, as
  ``LFR`` and an ``RTT`` trap frame assign it) must not read rows past the
  allocated area; the run must stay at ``FRALimit`` rows and, under
  ``--sanitize``, report no sanitizer failure.

With ``--baseline`` a real 2/2, 2/4 and 4/4 nested-call image is run through
``LOG=1`` on a pre-change ``em_int`` and on the staged one; exit status,
stdout, stderr and the whole ``int.log`` must be byte-identical, with the
default mask and with ``RAWSTACK``/``GDA``/``HEAP`` plus an explicit mask.

Exit status: 0 pass, 1 failure, 77 required artifacts absent.

Usage:
  python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2
  python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2 --sanitize \\
      --workdir .obj/diagnostic-slots/san
  python3 tests/wide-model/diagnostic-slots.py --obj .obj/w2 \\
      --baseline .obj/diagnostic-slots/base/em_int
"""

import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "util/int"
WITNESS = Path(__file__).with_suffix(".c")
LITERAL = bytes((0x10, 0x92, 0x54, 0xfe, 0x98, 0xba, 0xdc, 0xfe))
MODELS = ((2, 2), (2, 4), (4, 4), (4, 8))
STACK_BYTES, DATA_BYTES, FRA_BYTES = 64, 32, 16

NESTED = """ mes 2,{w},{p}
 exp $_m_a_i_n
 pro $_m_a_i_n,{w}
 loc {value}
 stl -{w}
 lal -{w}
 loc 7
 cal $relay
 asp {args}
 lfr {w}
 ret {w}
 end {w}
 pro $relay,0
 lal {w}
 loi {p}
 lol 0
 cal $leaf
 asp {args}
 lfr {w}
 ret {w}
 end 0
 pro $leaf,0
 lol 0
 loc 7
 bne *1
 lil {w}
 ret {w}
1
 loc 0
 ret {w}
 end 0
"""


def width_value(pointer):
    return int.from_bytes(LITERAL[:pointer], "little")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", type=Path, default=Path(".obj/w2"))
    parser.add_argument("--workdir", type=Path, default=Path(".obj/diagnostic-slots/check"))
    parser.add_argument("--cc", default=os.environ.get("HOSTCC", "cc"))
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--baseline", type=Path, help="pre-change em_int for the LOG=1 comparison")
    parser.add_argument("--baseline-source", action="store_true",
                        help="rebuild the witness from a pre-change dump.c/memdirect.h as a RED control")
    parser.add_argument("--baseline-revision", default="6e0190387",
                        help="revision whose dump.c/memdirect.h the RED control rebuilds")
    args = parser.parse_args()

    obj = args.obj.resolve()
    work = args.workdir.resolve()
    includes = [obj / path for path in (
        "h/+h_hdr", "modules/src/em_data/+em_data_hdr", "modules/src/em_hostio/+em_hostio_hdr",
    )]
    archives = [obj / path for path in (
        "util/int/+interpreter_lib/interpreter.a",
        "modules/src/em_data/+em_data_lib/em_data.a",
        "modules/src/em_hostio/+em_hostio_lib/em_hostio.a",
    )]
    missing = [str(path) for path in includes + archives if not path.exists()]
    if args.baseline and not args.baseline.exists():
        missing.append(str(args.baseline))
    if missing:
        print("SKIP missing build artifacts: " + ", ".join(missing))
        return 77
    work.mkdir(parents=True, exist_ok=True)
    cc = shlex.split(args.cc)
    if args.sanitize:
        cc += ["-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
    env = dict(os.environ)
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")

    def build(binary, dump_source, extra_includes=()):
        subprocess.run(cc + ["-DUNREACHABLE_CODE=__builtin_unreachable()"]
                       + [f"-I{p}" for p in [*extra_includes, SOURCES, *includes]]
                       + [WITNESS, dump_source, *archives, "-lm", "-o", binary],
                       check=True, cwd=ROOT)

    witness = work / "diagnostic-slots"
    build(witness, SOURCES / "dump.c")

    def require(condition, name, detail=""):
        if not condition:
            sys.exit(f"FAIL {name}" + (f": {detail}" if detail else ""))
        print(f"PASS {name}")

    def run(*arguments, binary=None, tag=""):
        directory = work / ("probe-" + tag + "-".join(str(a) for a in arguments))
        directory.mkdir(exist_ok=True)
        result = subprocess.run([binary or witness, *map(str, arguments)], cwd=directory, env=env,
                                capture_output=True, text=True, timeout=30)
        log = (directory / "int.log").read_text() if (directory / "int.log").exists() else ""
        return result, log

    for word, pointer in MODELS:
        model = f"{word}/{pointer}"
        result, log = run(word, pointer)
        clean = result.returncode == 0 and not result.stdout and not result.stderr
        require(clean, f"{model} dump views run", (result.stdout + result.stderr)[-400:])
        value = width_value(pointer)

        # Every bracketed row in the whole log, and where each must appear:
        # one per stack view at 4, the saved PC field in the raw views, one
        # GDA row, one heap row and the two full FRA views.
        pc_addr = STACK_BYTES - (word + 4 * pointer + 4) + word + pointer
        for view, address, count in ((" d2", 4, 4), (" d2", pc_addr, 2),
                                     (" +1", 4, 1), (" *1", 20, 1)):
            found = len(re.findall(rf"^{re.escape(view)} +{address} +\d+ +\[\s*{value}\]",
                                   log, re.M))
            require(found == count, f"{model}{view} row at {address} shows the slot",
                    f"{found} rows, want {count} of {value}")
        fra_full = len(re.findall(r"^ d2 +FRA\[4\] +16 +\[\s*%d\]" % value, log, re.M))
        require(fra_full == 2, f"{model} FRA pointer rows", f"{fra_full} full rows")

        bracketed = re.findall(r"\[\s*(\d+)\]  \(", log)
        require(len(bracketed) == 10 and {int(row) for row in bracketed} == {value},
                f"{model} every pointer row holds the full {pointer}-byte slot",
                f"{len(bracketed)} rows, values {sorted({int(r) for r in bracketed})}")

        fra_byte = len(re.findall(r"^ d2 +FRA\[4\] +16 +\(Dp\)$", log, re.M))
        require(fra_byte == 2, f"{model} shortened FRA slot falls back to bytes",
                f"{fra_byte} byte rows")

        # The cut runs: no integer/pointer tag on the first byte, so neither
        # area may show a slot there.
        for view, first, limit in ((" *1", DATA_BYTES - word, DATA_BYTES),
                                   (" d2", STACK_BYTES - word, STACK_BYTES)):
            tags = [(first, "Fl")] + [(addr, "Dp") for addr in range(first + 1, limit)]
            missed = [f"{view} {addr} {tag}" for addr, tag in tags
                      if not re.search(rf"^{re.escape(view)} +{addr} +\d+ +\({tag}\)$",
                                       log, re.M)]
            require(not missed, f"{model}{view} cut tag run stays in the byte view",
                    ", ".join(missed))

        headers = re.findall(rf"STACK_DUMP\[{word}/{pointer}(, raw)?\]", log)
        raw = sum(1 for hit in headers if hit)
        require(raw == 3 and len(headers) == 4, f"{model} raw and formatted stack views",
                f"{raw} raw of {len(headers)} dumps")

    result, log = run(2, 4, "fra-unbacked")
    rows = re.findall(r"^ d2 +FRA\[", log, re.M)
    require(result.returncode == 0 and not result.stderr, "fra-unbacked runs",
            (result.stdout + result.stderr)[-400:])
    require(len(rows) == FRA_BYTES, "fra-unbacked stops at FRALimit",
            f"{len(rows)} rows for a {FRA_BYTES}-byte area")
    require("FRA: only 16 of 24 bytes are backed" in log, "fra-unbacked reports the clamp")

    if args.baseline_source:
        # RED control: the same gate against the pre-change diagnostic code.
        # It must show the low half of a wider slot and must read past the
        # allocated Function Return Area.
        base = work / "pre-change"
        base.mkdir(exist_ok=True)
        for name in ("dump.c", "memdirect.h"):
            (base / name).write_text(subprocess.run(
                ["git", "show", f"{args.baseline_revision}:util/int/{name}"], cwd=ROOT, check=True,
                capture_output=True, text=True).stdout)
        old = work / "diagnostic-slots-pre-change"
        build(old, base / "dump.c", [base])
        result, log = run(4, 8, binary=old, tag="pre-change-")
        rows = re.findall(r"\[\s*(\d+)\]  \(", log)
        truncated = width_value(4)
        require(result.returncode == 0 and rows and {int(row) for row in rows} == {truncated}
                and width_value(8) not in {int(row) for row in rows},
                "pre-change sources show only the low half of a 4/8 slot (RED control)",
                f"values {sorted({int(row) for row in rows})}")
        result, log = run(2, 4, "fra-unbacked", binary=old, tag="pre-change-")
        rows = re.findall(r"^ d2 +FRA\[", log, re.M)
        require(len(rows) > FRA_BYTES or "AddressSanitizer" in result.stderr,
                "pre-change sources read past the FRA allocation (RED control)",
                f"{len(rows)} rows for a {FRA_BYTES}-byte area, sanitizer "
                f"{'reported' if result.stderr else 'silent'}")

    if args.baseline:
        staging = obj / "staging/lib/ack"
        tools = {name: staging / name for name in ("em_encode", "em_ass", "em_int")}
        if not all(tool.exists() for tool in tools.values()):
            print("SKIP missing staged tools for --baseline")
            return 77
        for word, pointer in MODELS[:-1]:
            value = 42 << (8 * (word - 1))
            name = f"nested-{word}{pointer}"
            directory = work / name
            directory.mkdir(exist_ok=True)
            (directory / "nested.em").write_text(
                NESTED.format(w=word, p=pointer, args=word + pointer, value=value))
            subprocess.run([tools["em_encode"], "nested.em", "nested.k"], cwd=directory, check=True)
            subprocess.run([tools["em_ass"], "-o", "nested.out", "nested.k"], cwd=directory,
                           check=True)

            def replay(binary, flags):
                result = subprocess.run(["em_int", "LOG=1", *flags, "nested.out"],
                                        executable=str(binary), cwd=directory, capture_output=True,
                                        env=env, timeout=30)
                return (result.returncode, result.stdout, result.stderr,
                        (directory / "int.log").read_bytes())

            for flags, view in (([], "default"),
                                (["RAWSTACK=1", "GDA=1", "HEAP=1", "LOGMASK=d2+1*1"],
                                 "raw stack, GDA and heap")):
                before = replay(args.baseline.resolve(), flags)
                after = replay(tools["em_int"], flags)
                active = b"STACK_DUMP" in after[3] and (b"GDA_DUMP" in after[3] or not flags)
                require(after[:3] == (42, b"", b"") and active,
                        f"{name} {view} logging is active",
                        f"exit {after[0]}, {len(after[3])} log bytes")
                require(after == before, f"{name} {view} log is byte-identical",
                        f"{len(after[3])} vs {len(before[3])} log bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
