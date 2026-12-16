#!/usr/bin/env python3
"""Verify EM library sizing through the installed compact encoder and assembler."""
import argparse
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=Path(".obj/staging"))
    args = parser.parse_args()
    tools = args.staging.resolve() / "lib" / "ack"

    with TemporaryDirectory(prefix="ack-em-archive-") as directory:
        work = Path(directory)

        def run(tool, *arguments):
            if os.name == "nt":
                tool += ".exe"
            return subprocess.run([tools / tool, *arguments], cwd=work, capture_output=True, timeout=30)

        sources = {
            "main": " mes 2,4,4\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n"
                    " cal $helper\n lfr 4\n ret 4\n end 0\n",
            "helper": " mes 2,4,4\n mes 8,$helper\n exp $helper\n pro $helper,0\n"
                      " loc 0\n ret 4\n end 0\n",
        }
        for name, source in sources.items():
            (work / f"{name}.e").write_bytes(source.encode("ascii"))
            run("em_encode", f"{name}.e", f"{name}.k").check_returncode()
        run("em_ass", "-o", "direct.out", "main.k", "helper.k").check_returncode()
        expected = (work / "direct.out").read_bytes()
        helper = (work / "helper.k").read_bytes()

        def assemble(magic, size):
            header = struct.pack("<H14s8xHH", magic, b"helper.k", size >> 16, size & 0xFFFF)
            (work / "helper.ma").write_bytes(header + helper + bytes(len(helper) % 2))
            return run("em_ass", "-o", "archive.out", "main.k", "helper.ma")

        for magic in (0o177454, 0o177545):
            assemble(magic, len(helper)).check_returncode()
            assert (work / "archive.out").read_bytes() == expected
            for size in (0, 1, 0x80000000, 0xFFFFFFFF):
                failure = assemble(magic, size)
                assert failure.returncode == 1, (magic, size, failure)
                assert b"invalid EM archive member size" in failure.stderr, (magic, size, failure)
    print("Both EM archive formats match direct linking and refuse invalid member sizes")


if __name__ == "__main__":
    main()
