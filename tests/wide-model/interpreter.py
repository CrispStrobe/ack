#!/usr/bin/env python3
"""Run bounded 4/8 images emitted by the real compact EM assembler."""

import argparse
from pathlib import Path
import struct
import tempfile

from loadfile import CON, CEND, END, EXP, NOP, PRO, RET, assemble, const
from loadfile import bss, data_pointer, fixture, integer_literal, label, pname, read_image, run, sizes, success

# Compact opcodes, not the interpreter bytecodes in etc/ip_spec.t.
CMP, LDE, LOI = 29, 61, 72


def image(ass, work, name, body, bits=0x800000000000000C, *, pad=0):
    entry = pname(b"_m_a_i_n")
    typed = integer_literal(252, 8, str(bits).encode())
    module = (sizes(4, 8)
              + label(2) + bytes([CON]) + const(42) + bytes([CEND])
              + (bss(pad) if pad else b"")
              + label(1) + bytes([CON]) + data_pointer() + bytes([CEND])
              + label(3) + bytes([CON]) + typed + bytes([CEND])
              + bytes([EXP]) + entry + bytes([PRO]) + entry + const(0)
              + body + bytes([RET]) + const(4) + bytes([END]) + const(0))
    result, path = assemble(ass, work, name, [module], ["--wide"])
    raw = success(result, path)
    header, _, records, procedures = read_image(raw)
    assert header[:2] == (4, 8) and header[-1] == 32 + pad, header
    assert procedures == [(0, 0)], procedures
    assert records[:3] == [(3, [0]), (0, 2), (3, [42])], records
    assert records[-2:] == [(4, [12]), (2, list(struct.pack("<Q", bits)))], records
    return path, raw


def lde(number):
    return bytes([LDE]) + label(number)


def expect_status(result, status):
    assert result.stdout == b"", result
    assert result.stderr == b"", result
    assert result.returncode == status, (status, result)


def expect_refusal(result, diagnostic):
    assert result.stdout == b"", result
    assert result.returncode == 1 and diagnostic in result.stderr, (diagnostic, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--em-ass", required=True, type=Path)
    parser.add_argument("--em-int", required=True, type=Path)
    args = parser.parse_args()
    ass, interp = args.em_ass.resolve(), args.em_int.resolve()
    with tempfile.TemporaryDirectory(prefix="em44w-interpreter-") as temp:
        work = Path(temp)
        compare = lde(3) + lde(1) + bytes([CMP])
        indirect = bytes([LOI]) + const(4)
        path, raw = image(ass, work, "high", compare)
        expect_refusal(run([interp, path], work), b"Bad pointersize in loadfile")
        expect_status(run([interp, "--wide", path], work), 1)
        low_path, _ = image(ass, work, "low", compare, 12)
        expect_status(run([interp, "--wide", low_path], work), 0)
        path, _ = image(ass, work, "reverse", lde(1) + lde(3) + bytes([CMP]))
        expect_status(run([interp, "--wide", path], work), 255)
        print("PASS unsigned pointer compare distinguishes upper slot bits; default refuses 4/8")

        for pad, opcode in [(0, b"\x8a"), (1024, b"\x89"), (131072, b"\xff\x04")]:
            path, variant = image(ass, work, f"indirect-{pad}", lde(1) + indirect, pad=pad)
            assert read_image(variant)[1].startswith(opcode), read_image(variant)[1]
            expect_status(run([interp, "--wide", path], work), 42)
        print("PASS relocated pointer dereference returns an independent word value")

        for name, bits in [("truncated-address", 0x800000000000000C),
                           ("wrapped-address", 0xFFFFFFFFFFFFFFFC),
                           ("past-data", 32), ("unaligned-address", 13)]:
            path, _ = image(ass, work, name, lde(3) + indirect, bits)
            expect_refusal(run([interp, "--wide", path], work), b"invalid data address")
        path, _ = image(ass, work, "unsupported", bytes([NOP]))
        expect_refusal(run([interp, "--wide", path], work), b"unsupported opcode")
        path, _ = image(ass, work, "underflow", bytes([CMP]))
        expect_refusal(run([interp, "--wide", path], work), b"stack underflow")
        path, _ = image(ass, work, "overflow", lde(1) * 513)
        expect_refusal(run([interp, "--wide", path], work), b"stack overflow")
        expect_refusal(run([interp, "--wide", "-n1", path], work), b"bad option")
        result, narrow = assemble(ass, work, "narrow", [fixture(4, 4)])
        success(result, narrow)
        expect_refusal(run([interp, "--wide", narrow], work), b"requires a version 3 4/8 loadfile")
        print("PASS invalid dereferences, unsupported instruction/options and stack bounds refused")

        # Mutations of independently parsed, known-good assembler output.
        malformed = work / "malformed.out"
        ntext = struct.unpack_from("<Q", raw, 16)[0]
        repeat = 80 + ntext + 6  # Type 3 header + first word (LIN).
        pointer = repeat + 9 + 6  # Skip repetition and target word descriptor.
        assert raw[pointer:pointer + 10] == b"\x04\x01" + struct.pack("<Q", 12)
        for name, content, diagnostic in [
            ("header", raw[:79], b"truncated loadfile"),
            ("reserved", raw[:72] + struct.pack("<Q", 1) + raw[80:], b"reserved field"),
            ("high-text-size", raw[:16] + struct.pack("<Q", ntext | (1 << 32)) + raw[24:],
             b"32-bit image limit"),
            ("large-data-size", raw[:56] + struct.pack("<Q", 2 << 20) + raw[64:],
             b"unsupported segment sizes"),
            ("repeat", raw[:repeat + 1] + struct.pack("<Q", 1 << 32) + raw[repeat + 9:],
             b"data repetition exceeds"),
            ("pointer-record", raw[:pointer + 2] + struct.pack("<Q", (1 << 32) | 12)
             + raw[pointer + 10:], b"invalid image data pointer"),
            ("instruction-pointer-record", raw[:pointer] + b"\x05" + raw[pointer + 1:],
             b"unsupported data descriptor"),
            ("procedure", raw[:-8] + struct.pack("<Q", 1 << 32), b"unsupported procedure"),
            ("trailer", raw + b"\x00", b"trailing bytes"),
            ("bad-text-padding", raw[:80 + ntext - 1] + b"\x01" + raw[80 + ntext:],
             b"nonzero text padding"),
            ("end-of-text-operand", raw[:85] + b"\x8a\x03\x8a" + raw[88:],
             b"truncated instruction"),
        ]:
            malformed.write_bytes(content)
            result = run([interp, "--wide", malformed], work)
            assert result.returncode == 1 and diagnostic in result.stderr, (name, diagnostic, result)
            assert result.stdout == b"", result
        print("PASS malformed header, records, procedure and trailer refused")


if __name__ == "__main__":
    main()
