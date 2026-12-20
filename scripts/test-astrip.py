#!/usr/bin/env python3
"""Check ACK object stripping and file errors through the real host utility."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    payload = bytes(range(256)) * 3 + b"END"
    strings = b"demo\0"
    section = struct.pack("<5I", 0, len(payload), 40, len(payload), 1)
    relocation = struct.pack("<HHHI", 3, 2, 0, 0)
    symbol = struct.pack("<IHHI", 40 + len(payload) + len(relocation) + 12, 0x81, 0, 3)
    header = struct.pack("<6H2I", 0x202, 0, 4, 1, 1, 1, len(payload), len(strings))
    stripped = struct.pack("<6H2I", 0x202, 0, 0, 1, 0, 0, len(payload), 0)
    return header + section + payload + relocation + symbol + strings, stripped + section + payload


def build(args, work):
    wasm = args.model == "wasm32"
    long_width = 8 if args.model == "lp64" else 4
    model = work / "model.h"
    model.write_text(f'_Static_assert(sizeof(long) == {long_width}, "unexpected long width");\n')
    flags = ["-std=gnu11", "-O2", "-Ih", "-Imodules/src/object",
             "-Imodules/src/system", "-Imodules/h", "-Imodules/src/data", "-include", model]
    if args.sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    if wasm:
        flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
    target = work / ("astrip.js" if wasm else "astrip.exe")
    objects = ("rd", "rd_bytes", "wr", "wr_bytes")
    system = ("maketempfile", "tmpdir")
    subprocess.run([args.cc, *flags, "-include", "tests/host/astrip-io.h",
                    "util/amisc/astrip.c", "tests/host/astrip-io.c",
                    *(f"modules/src/object/{name}.c" for name in objects),
                    *(f"modules/src/system/{name}.c" for name in system),
                    "modules/src/data/astring.c", "-o", target],
                   cwd=ROOT, timeout=180, check=True)
    return ["node", target] if wasm else [target]


def check(command, work):
    source, expected = fixture()
    path = work / "input.o"
    env = dict(os.environ, TMPDIR=str(work), TMP=str(work))

    def run(label, inputs, status, diagnostic="", failure="", written=expected, original=source):
        path.write_bytes(original)
        result = subprocess.run([*command, *inputs], cwd=work, timeout=20,
                                env=dict(env, ACK_TEST_ASTRIP_FAILURE=failure),
                                capture_output=True, text=True)
        if result.returncode != status or result.stdout or diagnostic not in result.stderr:
            raise ValueError(f"{label}: unexpected result {result}")
        if (not diagnostic and result.stderr) or path.read_bytes() != written:
            raise ValueError(f"{label}: unexpected diagnostic or object bytes {result.stderr!r}")
        if list(work.glob("ack.ack-*.dat")):
            raise ValueError(f"{label}: staging file left behind")

    run("strip", [path.name], 0)
    run("missing-first-in-processing-order", [path.name, "missing.o"], 1,
        "cannot open missing.o")
    run("missing-last-in-processing-order", ["missing.o", path.name], 1,
        "cannot open missing.o")
    run("staging-open", [path.name], 2, "cannot create temp file", "open", source)
    run("staging-flush", [path.name], 1, "cannot finish temp file", "flush", source)
    run("output-close", [path.name], 2, "write error on input.o", "close")
    truncated = source[:len(expected) - 1]
    run("short-input", [path.name], 1, "unexpected eof on input.o",
        written=truncated, original=truncated)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=("lp64", "llp64", "wasm32"))
    parser.add_argument("--cc", required=True)
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        check(build(args, work), work)
    print(f"{args.model}: byte-exact stripping and six file error cases passed")


if __name__ == "__main__":
    main()
