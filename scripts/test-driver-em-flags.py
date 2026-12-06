#!/usr/bin/env python3
"""Check the native ACK driver's interpreter flags in linked EM images."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile


MODELS = {"em22": (2, 2), "em24": (2, 4), "em44": (4, 4), "emvm": (2, 2)}
# The first five command lines exercise TEST and the order of repeated options.
# The final cases exercise grouped flags and selective clearing.
CASES = (
    ((), 0o01),
    (("--t",), 0),
    (("-+t",), 0o01),
    (("--t", "-+t"), 0o01),
    (("-+t", "--t"), 0),
    (("--t", "-+pfce"), 0o56),
    (("-+pfce", "--pfce"), 0o01),
    (("-+pf", "--tf"), 0o02),
)


def check(staging, target, work):
    word, pointer = MODELS[target]
    source = work / "overflow.e"
    source.write_text(f" mes 2,{word},{pointer}\n exp $_m_a_i_n\nlimit\n"
                      f" con {(1 << (8 * word - 1)) - 1}\n pro $_m_a_i_n,0\n"
                      f" loc 0\n sim\n loe limit\n loc 1\n adi {word}\n asp {word}\n"
                      " loc 0\n loc 1\n mon\n end 0\n")
    image = work / "linked.out"
    driver = [staging / "bin/ack", "-m" + target, "-O0"]
    env = dict(os.environ, ACKDIR=str(staging))
    for options, expected in CASES:
        subprocess.run([*driver, *options, "-o", image, source], cwd=work, env=env,
                       check=True, timeout=30)
        # e.out Part 1: magic, flags, unresolved, version, word size, pointer size.
        header = struct.unpack_from("<6H", image.read_bytes())
        if header != (0o7255, expected, 0, 3, word, pointer):
            raise ValueError(f"{target} {options}: got header {header}, expected flags {expected:#o}")
        if target != "emvm" and expected in (0, 1):
            result = subprocess.run([staging / "lib/ack/em_int", image], cwd=work,
                                    capture_output=True, timeout=15)
            if (result.returncode != expected or result.stdout or
                    (b"Integer overflow" not in result.stderr if expected else result.stderr != b"")):
                raise ValueError(f"{target} {options}: exit {result.returncode}, "
                                 f"stdout {result.stdout!r}, stderr {result.stderr!r}")
    invalid = subprocess.run([*driver, "-+q", "-o", work / "bad.out", source],
                             cwd=work, env=env, capture_output=True, timeout=30)
    if not invalid.returncode or b"bad interpreter option" not in invalid.stderr:
        raise ValueError(f"{target}: invalid interpreter option was not diagnosed by the assembler")
    print(f"{target}: {len(CASES)} image headers and invalid-option refusal passed")



def check_pascal(staging, work):
    # The Pascal frontend uses --d for its long type. It can share a command
    # with --t, but the assembler must receive only interpreter options.
    source = work / "long.p"
    source.write_text("program probe(output); var x: long; "
                      "begin x := 30000; x := x + x; writeln(x:1) end.\n")
    image = work / "long.out"
    for options, expected in [(["--d"], 1), (["--d", "--t"], 0)]:
        subprocess.run([staging / "bin/ack", "-mem22", *options, "-o", image, source],
                       cwd=work, env=dict(os.environ, ACKDIR=str(staging)), check=True, timeout=30)
        flags = struct.unpack_from("<H", image.read_bytes(), 2)[0]
        result = subprocess.run([staging / "lib/ack/em_int", image], cwd=work,
                                capture_output=True, check=True, timeout=15)
        if flags & 1 != expected or result.stdout != b"60000\n" or result.stderr:
            raise ValueError(f"Pascal {options}: flags {flags:#o}, result {result}")
    print("em22: Pascal --d produced 60000 with both TEST settings")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        for target in MODELS:
            work = Path(directory) / target
            work.mkdir()
            check(args.staging.resolve(), target, work)
        check_pascal(args.staging.resolve(), Path(directory))


if __name__ == "__main__":
    main()
