#!/usr/bin/env python3
"""Check quoted IEEE operands through actual assemblers and MIPS MCG.

Object sections are compared with independent IEEE byte patterns. This checks
code generation and assembly; it does not claim target execution.
"""

import argparse
import os
from pathlib import Path
import struct
import subprocess


ROOT = Path(__file__).resolve().parents[1]
VALUES = ("inf", "-inf", "nan", "-nan", "0.0", "-0.0", "1.5", "-1.5")
BITS = {
    4: ("7f800000", "ff800000", "7fc00000", "ffc00000",
        "00000000", "80000000", "3fc00000", "bfc00000"),
    8: ("7ff0000000000000", "fff0000000000000", "7ff8000000000000", "fff8000000000000",
        "0000000000000000", "8000000000000000", "3ff8000000000000", "bff8000000000000"),
}


def emitted(path):
    """Read section bytes using the on-disk layout documented in h/out.h."""
    data = path.read_bytes()
    if len(data) < 20:
        raise RuntimeError(str(path) + ": truncated object header")
    magic, stamp, flags, sections, relocations, names, size, strings = struct.unpack_from("<6H2I", data)
    if magic != 0x0202 or not 0 < sections <= 64 or len(data) < 20 + 20 * sections:
        raise RuntimeError(str(path) + ": invalid ACK object header")
    result = bytearray()
    for index in range(sections):
        base, memory_size, offset, length, alignment = struct.unpack_from("<5I", data, 20 + 20 * index)
        if offset + length > len(data):
            raise RuntimeError(str(path) + ": truncated object section")
        result.extend(data[offset:offset + length])
    if len(result) != size:
        raise RuntimeError(str(path) + ": inconsistent emitted section size")
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack-dir", type=Path, default=ROOT / ".obj/staging")
    args = parser.parse_args()
    stage = args.ack_dir.resolve()
    output = ROOT / ".obj/c-runtime/assembler-floats"
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(stage), TMPDIR=str(output))
    suffix = ".exe" if os.name == "nt" else ""

    def run(command, *, data=None, diagnostic=None):
        result = subprocess.run(list(map(str, command)), input=data, cwd=output,
                                env=env, capture_output=True, timeout=30)
        stderr = result.stderr.decode(errors="replace")
        if (result.returncode < 0 or
                (result.returncode == 0) != (diagnostic is None) or
                (diagnostic and diagnostic not in stderr)):
            raise RuntimeError("unexpected compiler result: " + repr(command)
                               + "\n" + stderr)
        return result.stdout

    def expected(platform):
        little = platform != "linux68k"
        return b"".join(bytes.fromhex(value)[::(-1 if little else 1)]
                        for width in (4, 8) for value in BITS[width])

    def assemble(platform, name, text, *, diagnostic=None):
        source = output / (platform + "-" + name + ".s")
        obj = source.with_suffix(".o")
        source.write_text(text)
        if obj.exists():
            obj.unlink()
        run([stage / "lib/ack" / platform / ("as" + suffix), "-o", obj, source],
            diagnostic=diagnostic)
        return emitted(obj) if diagnostic is None else None

    checks = 0
    for platform in ("linux386", "linux68k", "linuxmips"):
        # These labels prove special-value spellings were not reserved globally.
        text = ".sect .data\ninf:\n.dataf4 " + ",".join('"' + v + '"' for v in VALUES)
        text += "\nnan:\n.dataf8 " + ",".join('"' + v + '"' for v in VALUES) + "\n"
        if assemble(platform, "specials", text) != expected(platform):
            raise RuntimeError(platform + ": quoted IEEE operands emitted incorrect bytes")
        checks += 16

        # Quoting the ordinary finite spelling preserves its existing encoding.
        ordinary = assemble(platform, "finite", ".sect .data\n.dataf4 1.0\n.dataf8 -1.0\n")
        quoted = assemble(platform, "finite-quoted", '.sect .data\n.dataf4 "1.0"\n.dataf8 "-1.0"\n')
        one = ("3f800000bff0000000000000" if platform == "linux68k"
               else "0000803f000000000000f0bf")
        if ordinary != quoted or ordinary != bytes.fromhex(one):
            raise RuntimeError(platform + ": finite floating operand size or bytes changed")
        checks += 2

        for index, value in enumerate(("", "nan(payload)", "infjunk", "1.0junk",
                                       r"inf\000junk", r"nan\000", r"1.0\000junk")):
            assemble(platform, "invalid-" + str(index), '.sect .data\n.dataf8 "' + value + '"\n',
                     diagnostic="invalid floating point constant")
            checks += 1
        # The legacy unary minus adds a byte before the fixed conversion buffer.
        # A 39-character unsigned number therefore cannot use this path safely.
        assemble(platform, "negative-bound", ".sect .data\n.dataf8 -1." + "0" * 37 + "\n",
                 diagnostic="floating point constant too long")
        checks += 1

    # Exercise the MCG emitter itself, including its canonical inf/nan spellings.
    text = " mes 2,4,4\n exa constants\nconstants\n"
    for width in (4, 8):
        for value in VALUES:
            text += " con " + ("+" if value in ("inf", "nan") else "") + value + "F" + str(width) + "\n"
    compact = output / "constants.k"
    compact.write_bytes(run([stage / "lib/ack" / ("em_encode" + suffix)], data=text.encode("ascii")))
    assembly = output / "constants.s"
    run([stage / "lib/ack/linuxmips" / ("mcg" + suffix), "-o", assembly, compact])
    text = assembly.read_text()
    for width in (4, 8):
        for value in VALUES:
            if '.dataf' + str(width) + ' "' + value + '"' not in text:
                raise RuntimeError("MIPS MCG did not quote floating operand " + value)
    optimized = run([stage / "lib/ack/linuxmips" / ("top" + suffix)], data=text.encode("ascii"))
    if assemble("linuxmips", "mcg", optimized.decode("ascii")) != expected("linuxmips"):
        raise RuntimeError("MIPS MCG/optimizer/assembler IEEE bytes changed")
    checks += 16
    print("Assembler IEEE transport: " + str(checks)
          + " checks passed (i386, m68k, MIPS objects; MCG transport; malformed operands)")


if __name__ == "__main__":
    main()
