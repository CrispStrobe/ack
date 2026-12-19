#!/usr/bin/env python3
"""Check unsigned 32-bit archive timestamps and time_t clamping in aal."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def member_date(archive, wanted):
    data = archive.read_bytes()
    if int.from_bytes(data[:2], "little") != 0o177454:
        raise RuntimeError("not an ACK archive")
    offset = 2
    while offset < len(data):
        if offset + 26 > len(data):
            raise RuntimeError("truncated archive header")
        name = data[offset:offset + 14].split(b"\0", 1)[0].decode("ascii")
        high = int.from_bytes(data[offset + 14:offset + 16], "little")
        low = int.from_bytes(data[offset + 16:offset + 18], "little")
        date = (high << 16) | low
        size = (int.from_bytes(data[offset + 22:offset + 24], "little") << 16) \
            | int.from_bytes(data[offset + 24:offset + 26], "little")
        if name == wanted:
            return date
        offset += 26 + size + (size & 1)
    raise RuntimeError("archive member not found: " + wanted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aal", type=Path, default=Path(".obj/staging/bin/aal"))
    args = parser.parse_args()
    aal = args.aal.resolve()
    if not aal.is_file():
        raise RuntimeError("aal not found: " + str(aal))

    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        cases = [
            ("post2038", 0x90000001, 0x90000001),
            ("over2106", 0x100000005, 0xFFFFFFFF),
        ]
        for name, stamp, expected in cases:
            source = work / (name + ".txt")
            source.write_text("timestamp fixture\n")
            os.utime(source, (stamp, stamp))
            actual = int(os.stat(source).st_mtime)
            if actual != stamp:
                raise RuntimeError(f"filesystem clamped timestamp {stamp:#x} to {actual:#x}")
            archive = work / (name + ".a")
            result = subprocess.run(
                [str(aal), "qc", str(archive), str(source)],
                cwd=work, capture_output=True, text=True, timeout=30,
            )
            if result.returncode != 0:
                raise RuntimeError("aal failed:\n" + result.stdout + result.stderr)
            got = member_date(archive, name + ".txt")
            if got != expected:
                raise RuntimeError(f"{name}: stored {got:#x}, expected {expected:#x}")

    print("archive timestamp unsigned range and clamping passed")


if __name__ == "__main__":
    main()
