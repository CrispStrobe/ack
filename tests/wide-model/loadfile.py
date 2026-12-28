#!/usr/bin/env python3
"""Check real em_ass output against the EM loadfile wire format."""

import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile


# Hand-encoded compact EM (h/em_table), not a round trip through EM readers.
MAGIC = b"\xad\x00"
BSS, CON, END, EXA, EXP, MES, PRO = 150, 151, 152, 153, 155, 159, 160
ASP, LAE, LOC, NOP, RET = 8, 57, 69, 86, 88
CST4, CST8, DOFF, PNAM, CEND = 246, 247, 248, 249, 255

# Captured by assembling the same fixture at the pre-EM44W assembler revision
# (55a51654f8aa7e8b3a4e91f9347034b020c36fcf), without --wide.
NARROW_SHA256 = {
    (2, 2): "0c20c9c1b0689256b42cc3f437a1ec17d6014085805d25e7afcfa82807abd452",
    (2, 4): "7d8d1ca1aef182d0b0a1482def25638cd1e837a61dc17b99d17d7bcf2841b46f",
    (4, 4): "cd5706e59a54606eff8929f7bfc002c38cebb44f22cfaf436ad24fced17bfabd",
}


def const(value):
    if -120 <= value <= 119:
        return bytes([120 + value])
    return bytes([CST4]) + struct.pack("<i", value)


def label(number):
    return bytes([242, number])


def pname(name):
    return bytes([PNAM]) + const(len(name)) + name


def sizes(word, ptr):
    return MAGIC + bytes([MES]) + const(2) + const(word) + const(ptr) + bytes([CEND])


def main_proc(word, prefix=b"", *, locals_size=None):
    name = pname(b"_m_a_i_n")
    locals_arg = const(word if locals_size is None else locals_size)
    return (bytes([EXP]) + name + bytes([PRO]) + name + locals_arg
            + prefix + bytes([LOC]) + const(0) + bytes([RET]) + const(word)
            + bytes([END]) + locals_arg)


def fixture(word, ptr):
    helper = pname(b"helper")
    return (sizes(word, ptr)
            + label(1) + bytes([CON, DOFF]) + label(2) + const(-4) + bytes([CEND])
            + label(2) + bytes([CON]) + const(0x1234) + bytes([CEND])
            + bytes([PRO]) + helper + const(0) + bytes([RET]) + const(0)
            + bytes([END]) + const(0) + main_proc(word))


def data_pointer(addend=0):
    return bytes([DOFF]) + label(2) + const(addend)


def bss(count):
    return bytes([BSS]) + const(count) + const(0) + const(1)


def integer_literal(token, width, digits):
    return bytes([token]) + const(width) + const(len(digits)) + digits


def check_wide_records(ass, work):
    # Relocate both kinds of references across modules, using a negative addend.
    start = sizes(4, 8) + bytes([EXA]) + label(2)
    ref = data_pointer(-4)
    first = start + bytes([CON]) + ref + bytes([CEND]) + main_proc(
        4, bytes([LAE]) + ref + bytes([ASP]) + const(8))
    target = label(2) + bytes([CON]) + const(0x1234) + bytes([CEND])
    result, path = assemble(ass, work, "cross-module", [first, start + target], ["--wide"])
    raw = success(result, path)
    assert read_image(raw) == (
        (4, 8, 12, 4, 1, 0, 0, 24), bytes([255, 1, 0, 0, 0, 16, 46, 0, 198, 0, 0, 0]),
        [(3, [0]), (0, 2), (4, [16]), (3, [0x1234])], [(4, 0)],
    ), read_image(raw)
    print("PASS cross-module data and text relocations", hashlib.sha256(raw).hexdigest())

    # 2 GiB of logical data in a tiny serialized file. A high-bit-set 32-bit
    # data offset is zero-extended into its 8-byte slot; it isn't a file offset.
    high = sizes(4, 8) + bss(0x7FFFFFFC) + target
    data = high + bytes([CON]) + data_pointer() + bytes([CEND])
    # Inside main: nop; instruction label 1; con *1.
    iptr = bytes([NOP, 181, CON, 240, 1, CEND])
    result, path = assemble(ass, work, "high-data", [data + main_proc(4, iptr)], ["--wide"])
    raw = success(result, path)
    assert read_image(raw) == (
        (4, 8, 4, 7, 1, 0, 0, 0x8000001C), bytes([254, 94, 0, 198]),
        [(3, [0]), (0, 2), (3, [0]), (0, 0x1FFFFFFE), (3, [0x1234]), (4, [0x80000008]), (5, [2])],
        [(4, 0)],
    ), read_image(raw)
    print("PASS high data offset, repetition and instruction pointer records", hashlib.sha256(raw).hexdigest())

    signed = integer_literal(251, 2, b"-32768")
    unsigned = integer_literal(252, 2, b"65535")
    exact64 = integer_literal(252, 8, b"18364758544493064720")
    data = sizes(4, 8) + bytes([CON]) + signed + unsigned + exact64 + bytes([CEND])
    result, path = assemble(ass, work, "typed", [data + main_proc(4)], ["--wide"])
    raw = success(result, path)
    assert read_image(raw) == (
        (4, 8, 4, 5, 1, 0, 0, 24), bytes([0, 198, 0, 0]),
        [(3, [0]), (0, 2), (6, 0x8000), (7, 0xFFFF), (2, list(bytes.fromhex("1032547698badcfe")))], [(4, 0)],
    ), read_image(raw)
    print("PASS typed values remain distinct from pointers", hashlib.sha256(raw).hexdigest())


def check_refusals(ass, work):
    image = sizes(4, 8)
    target = label(2) + bytes([CON]) + const(1) + bytes([CEND])
    high = image + bss(0x7FFFFFFC) + target
    invalid = (
        ("invalid-42", [fixture(4, 2)], [], b"Illegal pointer size"),
        ("invalid-28", [fixture(2, 8)], ["--wide"], b"--wide requires 4/8"),
        ("invalid-88", [fixture(8, 8)], ["--wide"], b"Illegal word size"),
        ("wide-with-narrow", [fixture(4, 4)], ["--wide"], b"--wide requires 4/8"),
        ("mixed", [fixture(4, 8), sizes(4, 4)], ["--wide"], b"Inconsistent pointer size"),
        ("missing-module-sizes", [fixture(4, 8), MAGIC], ["--wide"], b"Missing size specification"),
        ("cst8", [image + main_proc(4, bytes([LOC, CST8]) + struct.pack("<Q", 1 << 32))],
         ["--wide"], b"EM44W does not support compact 8-byte operands"),
        ("procedure-constant", [image + bytes([CON]) + pname(b"_m_a_i_n") + bytes([CEND]) + main_proc(4)],
         ["--wide"], b"EM44W does not support procedure initializers"),
        ("exc", [image + main_proc(4, bytes([154]) + const(0) * 2)],
         ["--wide"], b"EM44W does not support exc"),
        ("unaligned-bss", [image + bytes([BSS]) + const(1) + bytes([250]) + const(1) + b"X"
                           + const(0) + main_proc(4)],
         ["--wide"], b"EM44W uninitialized BSS/HOL size must be a word multiple"),
        ("negative-locals", [image + main_proc(4, locals_size=-2)],
         ["--wide"], b"EM44W local area size must be a nonnegative word multiple"),
        ("oversized-typed-value", [image + bytes([CON]) + integer_literal(252, 2, b"65536")
                                   + bytes([CEND]) + main_proc(4)],
         ["--wide"], b"EM44W integer initializer out of range for declared size"),
        ("archive", [struct.pack("<H", 0o177545)], ["--wide"], b"EM44W does not support archives"),
        ("unresolved", [image + bytes([EXA]) + label(2) + bytes([CON]) + label(2) + bytes([CEND]) + main_proc(4)],
         ["--wide", "-U"], b"EM44W does not support unresolved references"),
        ("missing-entry", [image], ["--wide"], b"EM44W requires a defined entry procedure"),
        ("overflow-image", [image + bss(0x7FFFFFF8) * 2 + main_proc(4)],
         ["--wide"], b"EM44W text plus initialized and uninitialized data exceeds 32-bit size limit"),
        ("overflow-data-pointer", [image + bytes([CON]) + data_pointer(0x7FFFFFFF) + bytes([CEND])
                                   + bss(0x7FFFFFFC) + target + main_proc(4)],
         ["--wide"], b"EM44W data initializer address outside 32-bit image offsets"),
        ("overflow-text-operand", [high + main_proc(4, bytes([LAE]) + label(2))],
         ["--wide"], b"EM44W global text operand outside signed 32-bit range"),
        ("overflow-text-reloc", [image + bytes([EXA]) + label(2) + main_proc(4, bytes([LAE]) + label(2)),
                                 image + bytes([EXA]) + label(2) + bss(0x7FFFFFFC) + target],
         ["--wide"], b"EM44W global text operand outside signed 32-bit range"),
    )
    for name, modules, flags, diagnostic in invalid:
        refusal(*assemble(ass, work, name, modules, flags), diagnostic)
    print(f"PASS {len(invalid)} invalid width, unsupported operation and range refusals")


def check_narrow_options(ass, work):
    # Changing FB_COUNT must leave FB_EXTRA alone in both directions.
    for options, expected in [(["-+c"], 0o11), (["-+e", "--c"], 0o41)]:
        result, path = assemble(ass, work, f"flags-{expected}", [fixture(4, 4)], options)
        flags = struct.unpack_from("<H", success(result, path), 2)[0]
        assert flags == expected, (options, flags)

    # An unresolved global has no base address yet. Preserve both signed addends.
    for word, ptr in NARROW_SHA256:
        module = (sizes(word, ptr) + bytes([EXA]) + label(2) + bytes([CON])
                  + data_pointer(42) + data_pointer(-7) + bytes([CEND]) + main_proc(word))
        result, path = assemble(ass, work, f"unresolved-{word}-{ptr}", [module], ["-U"])
        records = read_image(success(result, path), expected_unresolved=1)[2]
        assert records[-1] == (4, [42, (1 << (8 * ptr)) - 7]), records
    print("PASS independent interpreter flags and unresolved data addends")


def read_image(raw, *, expected_unresolved=0):
    """Decode without ACK: serialized offsets are not virtual EM addresses."""
    magic, flags, unresolved, version, word, ptr, zero1, zero2 = struct.unpack_from("<8H", raw)
    assert (magic, flags, unresolved, version, zero1, zero2) == (0x0EAD, 1, expected_unresolved, 3, 0, 0)
    slot = {2: "H", 4: "I", 8: "Q"}[ptr]
    ntext, ndata, nproc, entry, nlines, szdata, zero1, zero2 = struct.unpack_from("<8" + slot, raw, 16)
    assert (zero1, zero2) == (0, 0)
    textpos = 16 + 8 * ptr
    pos = textpos + ntext
    text = raw[textpos:pos]
    records = []
    for _ in range(ndata):
        kind = raw[pos]
        pos += 1
        if kind == 0:
            count = struct.unpack_from("<" + slot, raw, pos)[0]
            pos += ptr
            records.append((kind, count))
            continue
        count = raw[pos]
        pos += 1
        if kind in (6, 7):
            assert count in (1, 2, 4) and pos + count <= len(raw)
            records.append((kind, int.from_bytes(raw[pos:pos + count], "little")))
            pos += count
            continue
        width = {2: 1, 3: word, 4: ptr, 5: ptr}[kind]
        end = pos + count * width
        assert end <= len(raw)
        records.append((kind, [int.from_bytes(raw[i:i + width], "little") for i in range(pos, end, width)]))
        pos = end
    procs = [struct.unpack_from("<2" + slot, raw, pos + i * 2 * ptr) for i in range(nproc)]
    assert pos + nproc * 2 * ptr == len(raw), "extra or missing procedure bytes"
    return (word, ptr, ntext, ndata, nproc, entry, nlines, szdata), text, records, procs


def run(argv, work):
    return subprocess.run(argv, cwd=work, capture_output=True, timeout=20)


def assemble(ass, work, name, modules, flags=()):
    output = work / (name + ".out")
    inputs = []
    for i, data in enumerate(modules):
        source = work / f"{name}-{i}.k"
        source.write_bytes(data)
        inputs.append(source)
    return run([ass, *flags, "-o", output, *inputs], work), output


def success(result, path):
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return path.read_bytes()


def refusal(result, path, diagnostic):
    assert result.returncode != 0 and diagnostic in result.stderr, (diagnostic, result)
    assert not path.exists(), path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--em-ass", required=True, type=Path)
    parser.add_argument("--em-int", required=True, type=Path)
    parser.add_argument("--baseline-ass", type=Path)
    args = parser.parse_args()
    ass, interp = args.em_ass.resolve(), args.em_int.resolve()
    with tempfile.TemporaryDirectory(prefix="em44w-loadfile-") as temp:
        work = Path(temp)
        result, path = assemble(ass, work, "wide", [fixture(4, 8)], ["--wide"])
        raw = success(result, path)
        assert read_image(raw) == (
            (4, 8, 4, 4, 2, 1, 0, 24), bytes([197, 0, 198, 0]),
            [(3, [0]), (0, 2), (4, [16]), (3, [0x1234])], [(0, 0), (4, 1)],
        ), read_image(raw)
        result = run([interp, path], work)
        assert result.returncode != 0 and b"Bad pointersize in loadfile" in result.stderr, result
        print("PASS exact 4/8 loadfile and narrow interpreter refusal", hashlib.sha256(raw).hexdigest(), flush=True)

        result, path = assemble(ass, work, "default-wide", [fixture(4, 8)])
        refusal(result, path, b"Illegal pointer size")
        for (word, ptr), baseline_hash in NARROW_SHA256.items():
            name = f"narrow-{word}-{ptr}"
            data = fixture(word, ptr)
            result, path = assemble(ass, work, name, [data])
            raw = success(result, path)
            assert read_image(raw)[0][:2] == (word, ptr)
            got_hash = hashlib.sha256(raw).hexdigest()
            assert got_hash == baseline_hash, (name, got_hash, baseline_hash)
            result = run([interp, path], work)
            assert result.returncode == 0, result
            if args.baseline_ass:
                result, path = assemble(args.baseline_ass.resolve(), work, f"{name}-baseline", [data])
                assert success(result, path) == raw, name
            print(f"PASS {word}/{ptr} byte-identical narrow loadfile and execution", got_hash)
        check_narrow_options(ass, work)
        check_wide_records(ass, work)
        check_refusals(ass, work)


if __name__ == "__main__":
    main()
