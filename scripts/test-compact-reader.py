#!/usr/bin/env python3
"""Check compact EM operand decoding in the Z80 and 6500 CG and i386 NCG."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile


# h/em_table. Use raw input so an encoder cannot normalize boundary cases.
MAGIC = struct.pack("<H", 173)
BSS, CON, END, EXA = 150, 151, 152, 153
DLB1, DLB2, DNAM, CST2, CST4, DOFF = 242, 243, 244, 245, 246, 248
SCON, ICON, UCON, CEND = 250, 251, 252, 255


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", type=Path, default=Path(".obj"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "input.em"
        check(args.obj / "mach/z80/+cg/cg", 2, path)
        check(args.obj / "mach/6500/+cg/cg", 2, path, b" ")
        check(args.obj / "plat/linux386/+ncg/ncg", 4, path)
