#!/usr/bin/env python3
"""Check both opcode generators and a POSIX interpreter linked with a test nice()."""

import argparse
import errno
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
# Exact switch tables produced by cbc4206d3 from etc/ip_spec.t.
TABLES = {
    "mkswitch": ("Pr", "2131bdff737abce633ce91209ecf70111ff0aa3179f6d87d2e31eb20dcd0c8a4"),
    "mkiswitch": ("Do", "1b564569709fa52c2e2ec4b1fe5aca9749006c01b168a93541bb2f0579f7bb9d"),
}


def check_table(tool, prefix, digest, work):
    out = work / "cases"
    spec = work / "spec"
    subprocess.run([tool, prefix, ROOT / "etc/ip_spec.t", out], check=True, timeout=10)
    if hashlib.sha256(out.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"{tool.name} changed the generated table")
    # Blank lines, CRLF and a final line without a newline are valid.
    spec.write_bytes(b"\r\nnop e- 94\r\nloc mP 1 0")
    subprocess.run([tool, prefix, spec, out], check=True, timeout=10)
    if out.read_bytes().count(b"case ") != 2:
        raise SystemExit(f"{tool.name} lost a valid row")
    invalid = ["nop", "nop e-", "loc 2", "loc u", "loc 4", "loc mP", "loc mP 1",
               "loc sN 1", "loc mP 1\n94", "loc mP 0 1", "loc mP 2 255", "nop e- 256", "nop e- -1",
               "nop e- 9x", "nop e- 1 2", "nop e-- 1", "nop NP- 1", "nop e- " + "9" * 300]
    if tool.name == "mkiswitch":
        invalid.append("xxx - 1")
    for row in invalid:
        spec.write_text("nop e- 94\n" + row + "\n")
        result = subprocess.run([tool, prefix, spec, out], capture_output=True, timeout=10)
        if result.returncode != 1 or b"spec:2:" not in result.stderr or out.read_bytes().count(b"case ") != 1:
            raise SystemExit(f"{tool.name} mishandled {row!r}: {result}")
    print(f"{tool.name} matched the reference and rejected {len(invalid)} malformed rows")


def check_nice(runner, width, work):
    # Leave 7 below both calls, then use that untouched word as the exit code.
    mon = bytes.fromhex("fe 59")
    nice = bytes.fromhex("97 00 22") + mon  # loc 34, mon
    text = bytes([7, 1]) + nice + bytes([2]) + nice + bytes([1]) + mon
    header = struct.pack("<8H", 0x0ead, 1, 0, 3, width, width, 0, 0)
    sizes = (len(text), 1, 1, 0, 0, 8, 0, 0)
    header += b"".join(n.to_bytes(width, "little") for n in sizes)
    # Eight initialized bytes for LIN/FIL, one procedure with zero locals.
    (work / "program.out").write_bytes(header + text + bytes([2, 8]) + bytes(8 + 2 * width))
    result = subprocess.run([runner, "L=m9", "program.out"], cwd=work, capture_output=True, timeout=10)
    trace = [line.split("Nice: ")[1] for line in (work / "int.log").read_text().splitlines()
             if "Nice: " in line]
    expected = [f"failed, incr = 1, errno = {errno.EPERM}", "succeeded, incr = 2"]
    if result.returncode != 7 or result.stdout or result.stderr or trace != expected:
        raise SystemExit(f"EM{width}{width} MON 34: {result}, trace {trace}")
    print(f"EM{width}{width} MON 34 failure, successful -1 and stack balance passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", type=Path, default=Path(".obj"))
    obj = parser.parse_args().obj.resolve() / "util/int"
    with tempfile.TemporaryDirectory() as tmp:
        for name, (prefix, digest) in TABLES.items():
            check_table(obj / ("+" + name) / name, prefix, digest, Path(tmp))
    for width in (2, 4):
        with tempfile.TemporaryDirectory() as tmp:
            check_nice(obj / "+test-nice/test-nice", width, Path(tmp))
