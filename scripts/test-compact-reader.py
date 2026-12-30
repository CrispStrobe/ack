#!/usr/bin/env python3
"""Check compact EM operand decoding in CG, NCG and em_ass."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile


# h/em_table. Use raw input so an encoder cannot normalize boundary cases.
MAGIC = struct.pack("<H", 173)
LOC, RET = 69, 88
BSS, CON, END, EXA, EXP, MES, PRO = 150, 151, 152, 153, 155, 159, 160
DLB1, DLB2, DNAM, CST2, CST4, DOFF = 242, 243, 244, 245, 246, 248
PNAM, SCON, ICON, UCON, CEND = 249, 250, 251, 252, 255


def number(value):
    if -120 <= value < 120:
        return bytes([120 + value])
    if -32768 <= value <= 32767:
        return struct.pack("<Bh", CST2, value)
    return struct.pack("<Bi", CST4, value)


def block(size, initializer):
    return MAGIC + bytes([BSS]) + number(size) + initializer + number(1)


def offset(name, value):
    return bytes([DOFF, DNAM]) + number(len(name)) + name + number(value)


def integer(tag, size, text):
    return bytes([tag]) + number(size) + number(len(text)) + text


def integer_cases(word, separator):
    def data(*args):
        return MAGIC + bytes([CON]) + integer(*args) + bytes([CEND])

    for tag, text, value in (
        (ICON, b"-2147483648", -2147483648),
        (ICON, b"2147483647", 2147483647),
        (UCON, b"2147483648", -2147483648),
        (UCON, b"4294967295", -1),
        # The C frontend uses I4 for unsigned long switch keys on EM22.
        (ICON, b"4294967295", -1),
        (ICON, b"+00019", 19),
        (ICON, b"-0000", 0),
    ):
        expected = b".data4" + separator + str(value).encode()
        yield f"{tag} {text!r}", data(tag, 4, text), [expected], None

    repeated = block(8, integer(UCON, 4, b"4294967295"))
    yield "repeat U4", repeated, [b".data4" + separator + b"-1"] * 2, None
    if word == 4:
        for tag, text, value in (
            (UCON, b"18446744073709551615", b"18446744073709551615"),
            (ICON, b"-9223372036854775808", b"-9223372036854775808"),
            (ICON, b"+00019", b"19"),
        ):
            yield f"wide {text!r}", data(tag, 8, text), [b".data8\t" + value], None
        packed = block(4, integer(UCON, 2, b"65535"))
        yield "packed U2", packed, [b".data4\t-1"], None
        values = (128, 2, 3, 254)
        packed = b"".join(integer(UCON, 1, str(n).encode()) for n in values)
        value = int.from_bytes(bytes(values), "little", signed=True)
        yield "packed U1", MAGIC + bytes([CON]) + packed + bytes([CEND]), [
            f".data4\t{value}".encode()
        ], None

    for size in (1, 2, 4, 8):
        for tag, value in ((ICON, -(1 << (size * 8 - 1)) - 1), (UCON, 1 << (size * 8))):
            source = data(tag, size, str(value).encode())
            yield f"overflow {value}", source, None, b"integer initializer out of range"
    for text in (b"", b"+", b"-", b"3bad", b"1\x002", b" 3", b"1\n"):
        yield f"malformed {text!r}", data(ICON, 4, text), None, b"invalid integer initializer"
    yield "negative U4", data(UCON, 4, b"-1"), None, b"invalid integer initializer"
    yield "bad size", data(ICON, 3, b"123"), None, b"bad integer initializer size"


def cases(word, separator=b"\t"):
    yield from integer_cases(word, separator)
    for value in (-7, 0, 7, -32768, 32767, -(2**31), 2**31 - 1):
        data = block(2 * word, offset(b"base", value))
        line = f".data{word}\t_base{value:+d}".encode()
        yield f"repeat {value}", data, [line, line], None

    # An initializer can fill a block larger than the temporary string table.
    yield "many copies", block(3000 * word, offset(b"base", -1)), [
        f".data{word}\t_base-1".encode()
    ] * 3000, None

    eof = b"unexpected EOF in compact EM"
    yield "magic", MAGIC[:1], None, eof
    yield "bad magic", b"xx", None, b"Bad format"
    yield "argument", MAGIC + bytes([EXA]), None, eof
    yield "one-byte label", MAGIC + bytes([EXA, DLB1]), None, eof
    yield "two-byte label", MAGIC + bytes([EXA, DLB2, 1]), None, eof
    yield "identifier", MAGIC + bytes([EXA, DNAM, 122]) + b"a", None, eof
    for tag, size in ((CST2, 2), (CST4, 4)):
        for count in range(size):
            data = MAGIC + bytes([END, tag]) + bytes(count)
            yield f"short operand {count}/{size}", data, None, eof

    yield "empty initializer", block(word, bytes([SCON, 120])), None, b"bad BSS initializer"
    yield "zero size", block(word, bytes([ICON, 120, 121, 48])), None, b"bad constant size"
    yield "partial copy", block(word, bytes([SCON, 123]) + b"abc"), None, b"bad BSS initializer"
    yield "negative size", block(-word, number(1)), None, b"bad BSS size"
    data = MAGIC + bytes([EXA, DNAM]) + number(2**31 - 1)
    yield "length overflow", data, None, b"string/identifier too long"
    if word == 4:
        # The i386 backend adds an underscore and has 512 bytes including NUL.
        for size in (499, 500):
            name = b"a" * size
            data = MAGIC + bytes([CON]) + offset(name, -(2**31)) + bytes([CEND])
            if size == 499:
                yield "last fitting offset", data, [b".data4\t_" + name + b"-2147483648"], None
            else:
                yield "oversized offset", data, None, b"identifier with offset too long"
        data = MAGIC + bytes([EXA, DNAM]) + number(511) + b"x" * 511
        yield "oversized identifier", data, None, b"identifier too long"


def check(tool, word, path, separator=b"\t"):
    count = 0
    for name, data, expected, diagnostic in cases(word, separator):
        path.write_bytes(data)
        result = subprocess.run([tool, path], capture_output=True, timeout=10)
        lines = [line for line in result.stdout.splitlines() if line.startswith(b".data")]
        if diagnostic:
            ok = result.returncode == 1 and diagnostic in result.stderr
        else:
            ok = result.returncode == 0 and lines == expected
        if not ok:
            raise SystemExit(f"{tool} {name}: exit {result.returncode}, "
                             f"output {result.stdout[-180:]!r}, error {result.stderr[-180:]!r}")
        count += 1
    print(f"{tool}: {count} compact EM cases passed")


def assembler_cases(word):
    # MES 2 declares the word and pointer widths. Supply a minimal entry
    # procedure so the assembler can write a complete load file.
    entry = bytes([PNAM]) + number(8) + b"_m_a_i_n"
    program = (bytes([EXP]) + entry + bytes([PRO]) + entry + number(0)
               + bytes([LOC]) + number(0) + bytes([RET]) + number(word) + bytes([END]) + number(0))

    def source(tag, size, text, wide=False):
        mes = bytes([MES]) + number(2) + number(word) + number(8 if wide else word) + bytes([CEND])
        return MAGIC + mes + bytes([CON]) + integer(tag, size, text) + bytes([CEND]) + program

    for size in (1, 2, 4):
        minimum = -(1 << (size * 8 - 1))
        maximum = (1 << (size * 8)) - 1
        for tag, text in ((ICON, str(minimum).encode()), (ICON, str(maximum).encode()),
                          (UCON, str(maximum).encode()), (ICON, b"+00019"), (ICON, b"-0000")):
            payload = (int(text) & maximum).to_bytes(size, "little")
            descriptor = bytes([6 if tag == ICON else 7, size])
            yield source(tag, size, text), False, descriptor + payload, None
        for tag, value in ((ICON, minimum - 1), (UCON, maximum + 1), (ICON, maximum + 1)):
            yield source(tag, size, str(value).encode()), False, None, b"integer initializer out of range"

    for text in (b"", b"+", b"-", b"3bad", b"1\x002", b" 3", b"1\n"):
        yield source(ICON, 4, text), False, None, b"invalid integer initializer"
    yield source(UCON, 4, b"-1"), False, None, b"invalid integer initializer"
    yield source(ICON, 4, b"18446744073709551617"), False, None, b"integer initializer out of range"
    for size in (0, -1, 3):
        yield source(ICON, size, b"1"), False, None, b"illegal object size"
    yield source(ICON, 8, b"9223372036854775808"), False, None, b"64-bit integer initializer out of range"
    if word == 4:
        yield source(ICON, 4, b"4294967295", True), True, None, b"EM44W integer initializer out of range"
        yield source(UCON, 4, b"4294967295", True), True, b"\x07\x04" + bytes([255]) * 4, None


def check_assembler(tool, path):
    output = path.with_suffix(".out")
    count = 0
    for word in (2, 4):
        for data, wide, expected, diagnostic in assembler_cases(word):
            path.write_bytes(data)
            output.unlink(missing_ok=True)
            args = ["--wide"] if wide else []
            result = subprocess.run([tool, *args, "-o", output, path], capture_output=True, timeout=10)
            if diagnostic:
                ok = result.returncode > 0 and diagnostic in result.stderr
            else:
                # Skip the header, padded text and the initial absolute area
                # (one zero word and its repeat descriptor, emitted by chkstart).
                image = output.read_bytes() if result.returncode == 0 else b""
                ptr = 8 if wide else word
                text = int.from_bytes(image[16:16 + ptr], "little")
                start = 16 + 8 * ptr + text + 2 + word + 1 + ptr
                ok = image.startswith(expected, start)
            if not ok:
                raise SystemExit(f"{tool} word {word} input {data!r}: exit {result.returncode}, "
                                 f"expected {diagnostic or expected!r}, error {result.stderr[-180:]!r}")
            count += 1
    print(f"{tool}: {count} EM22, EM44 and EM44W assembler cases passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", type=Path, default=Path(".obj"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "input.em"
        check(args.obj / "mach/z80/+cg/cg", 2, path)
        check(args.obj / "mach/6500/+cg/cg", 2, path, b" ")
        check(args.obj / "plat/linux386/+ncg/ncg", 4, path)
        check_assembler(args.obj / "util/ass/+ass/ass", path)
