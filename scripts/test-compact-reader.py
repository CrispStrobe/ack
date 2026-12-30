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
BSS, CON, END, EXA, EXP, HOL, MES, PRO = 150, 151, 152, 153, 155, 156, 159, 160
ILB1, DLB1, DLB2, DNAM, CST2, CST4, CST8, DOFF = 240, 242, 243, 244, 245, 246, 247, 248
PNAM, SCON, ICON, UCON, RESERVED, CEND = 249, 250, 251, 252, 254, 255


def number(value):
    if -120 <= value < 120:
        return bytes([120 + value])
    if -32768 <= value <= 32767:
        return struct.pack("<Bh", CST2, value)
    return struct.pack("<Bi", CST4, value)


def block(size, initializer, flag=None, pseudo=BSS):
    tail = number(1) if flag is None else flag
    return MAGIC + bytes([pseudo]) + number(size) + initializer + tail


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

    # BSS/HOL initialization flag validation: valid flags, invalid integers,
    # symbol tags, reserved tags, and missing operand.
    for pseudo_name, pseudo in (("bss", BSS), ("hol", HOL)):
        init_val = integer(ICON, word, b"7")
        yield f"{pseudo_name} flag 0", block(word, init_val, number(0), pseudo), [], None
        expected_init = [f".data{word}\t7".encode()]
        yield f"{pseudo_name} flag 1", block(word, init_val, number(1), pseudo), expected_init, None
        for bad_flag in (-1, 2):
            yield (f"{pseudo_name} flag {bad_flag}",
                   block(word, init_val, number(bad_flag), pseudo),
                   None, b"bad BSS initialization flag")
        for tag_name, flag_bytes in (
            ("dnam", bytes([DNAM]) + number(3) + b"sym"),
            ("dlb1", bytes([DLB1, 1])),
            ("ilb1", bytes([ILB1, 1])),
            ("cst8", bytes([CST8])),
            ("reserved", bytes([RESERVED])),
        ):
            yield (f"{pseudo_name} flag {tag_name}",
                   block(word, init_val, flag_bytes, pseudo),
                   None, b"bad argument type")
        yield f"{pseudo_name} missing flag", block(word, init_val, b"", pseudo), None, eof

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


def decode_loadfile(image):
    """Independently decode header counts and materialized data bytes."""
    magic, _flags, unresolved, version, word, ptr, z1, z2 = struct.unpack_from("<8H", image)
    assert (magic, unresolved, version, z1, z2) == (0x0EAD, 0, 3, 0, 0)
    slot = {2: "H", 4: "I", 8: "Q"}[ptr]
    ntext, ndata, nproc, _entry, _nlines, szdata, z1, z2 = struct.unpack_from("<8" + slot, image, 16)
    assert (z1, z2) == (0, 0)
    pos = 16 + 8 * ptr + ntext
    records = []
    materialized = 0
    prev_bytes = 0
    for _ in range(ndata):
        kind = image[pos]
        pos += 1
        if kind == 0:  # HEADREP
            count = struct.unpack_from("<" + slot, image, pos)[0]
            pos += ptr
            assert prev_bytes > 0
            materialized += prev_bytes * count
            records.append((kind, count))
            prev_bytes = 0
            continue
        count = image[pos]
        pos += 1
        if kind == 1:  # HEADBSS
            prev_bytes = count * word
            materialized += prev_bytes
            records.append((kind, count))
        elif kind == 2:  # HEADBYTE
            prev_bytes = count
            payload = image[pos:pos + count]
            pos += count
            materialized += prev_bytes
            records.append((kind, payload))
        elif kind in (3, 4, 5):  # CONST, DPTR, IPTR
            width = word if kind == 3 else ptr
            prev_bytes = count * width
            pos += prev_bytes
            materialized += prev_bytes
            records.append((kind, count))
        elif kind in (6, 7):  # ICON, UCON
            prev_bytes = count
            payload = image[pos:pos + count]
            pos += count
            materialized += prev_bytes
            records.append((kind, payload))
        else:
            raise AssertionError(f"unexpected data descriptor kind {kind}")
    assert pos + nproc * 2 * ptr == len(image)
    return {
        "word": word,
        "ptr": ptr,
        "ndata": ndata,
        "nproc": nproc,
        "szdata": szdata,
        "materialized": materialized,
        "records": records,
    }


def assembler_cases(word):
    # MES 2 declares the word and pointer widths. Supply a minimal entry
    # procedure so the assembler can write a complete load file.
    entry = bytes([PNAM]) + number(8) + b"_m_a_i_n"
    program = (bytes([EXP]) + entry + bytes([PRO]) + entry + number(0)
               + bytes([LOC]) + number(0) + bytes([RET]) + number(word) + bytes([END]) + number(0))

    def header(wide=False):
        mes = bytes([MES]) + number(2) + number(word) + number(8 if wide else word) + bytes([CEND])
        return MAGIC + mes

    def wrap(body, wide=False):
        return header(wide) + body + program

    def source(tag, size, text, wide=False):
        return wrap(bytes([CON]) + integer(tag, size, text) + bytes([CEND]), wide)

    # Force each wire width, including sign extension from CST2 to EM44.
    for tag, width in ((CST2, 2), (CST4, 4)):
        limit = 1 << (8 * width - 1)
        if width <= word:
            for value in (-limit, limit - 1):
                operand = bytes([tag]) + value.to_bytes(width, "little", signed=True)
                data = wrap(bytes([CON]) + operand + bytes([CEND]))
                expected = bytes([3, 1]) + value.to_bytes(word, "little", signed=True)
                yield data, False, expected, None
        prefix = header() + bytes([CON, tag])
        for length in range(width):
            yield prefix + bytes([255]) * length, False, None, b"end of file on input"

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


def assembler_bss_cases(word):
    entry = bytes([PNAM]) + number(8) + b"_m_a_i_n"
    program = (bytes([EXP]) + entry + bytes([PRO]) + entry + number(0)
               + bytes([LOC]) + number(0) + bytes([RET]) + number(word) + bytes([END]) + number(0))
    mes = bytes([MES]) + number(2) + number(word) + number(word) + bytes([CEND])

    def module(body, with_program=True):
        return MAGIC + mes + body + (program if with_program else b"")

    def bss_op(pseudo, size, initializer, flag):
        return bytes([pseudo]) + number(size) + initializer + flag

    # Operand tag validation on BSS/HOL initialization flag.
    for pseudo_name, pseudo in (("bss", BSS), ("hol", HOL)):
        init_w = integer(ICON, word, b"7")
        yield (f"{pseudo_name} flag 0", module(bss_op(pseudo, word, init_w, number(0))),
               (8 + word, 3, None), None)
        yield (f"{pseudo_name} flag 1", module(bss_op(pseudo, word, init_w, number(1))),
               (8 + word, 3, None), None)
        for bad_flag in (-1, 2):
            yield (f"{pseudo_name} flag {bad_flag}",
                   module(bss_op(pseudo, word, init_w, number(bad_flag))),
                   None, b"illegal last argument")
        for tag_name, flag_bytes in (
            ("dnam", bytes([DNAM]) + number(3) + b"sym"),
            ("dlb1", bytes([DLB1, 1])),
            ("ilb1", bytes([ILB1, 1])),
            ("cst8", bytes([CST8])),
            ("reserved", bytes([RESERVED])),
        ):
            yield (f"{pseudo_name} flag {tag_name}",
                   module(bss_op(pseudo, word, init_w, flag_bytes)),
                   None, b"bad argument type")
        yield (f"{pseudo_name} missing flag",
               module(bss_op(pseudo, word, init_w, b""), with_program=False),
               None, b"end of file on input")
        for flag in (0, 1):
            yield (f"zero {pseudo_name} flag {flag}", module(bss_op(pseudo, 0, init_w, number(flag))),
                   (8, 2, None), None)
        yield (f"zero {pseudo_name} empty string",
               module(bss_op(pseudo, 0, bytes([SCON]) + number(0), number(1))), (8, 2, None), None)
        yield (f"zero {pseudo_name} flag 2", module(bss_op(pseudo, 0, init_w, number(2))),
               None, b"illegal last argument")
        yield (f"zero {pseudo_name} flag reserved", module(bss_op(pseudo, 0, init_w, bytes([RESERVED]))),
               None, b"bad argument type")
        yield (f"zero {pseudo_name} flag dnam",
               module(bss_op(pseudo, 0, init_w, bytes([DNAM]) + number(3) + b"sym")),
               None, b"bad argument type")
        yield (f"zero {pseudo_name} missing flag", module(bss_op(pseudo, 0, init_w, b""), with_program=False),
               None, b"end of file on input")

    # Size accounting, repeat descriptors, alignment, and boundary refusals.
    # end_module() aligns databytes to wordsize, so the largest representable
    # data areas are 65534 (0xFFFE) on EM22 and 4294967292 (0xFFFFFFFC) on EM44.
    b1 = integer(ICON, 1, b"1")
    bw = integer(ICON, word, b"7")
    if word == 2:
        # EM22 max SZDATA = 65534 (0xFFFE), starting after 8-byte absolute area.
        yield ("em22 max bss byte", module(bss_op(BSS, 65526, b1, number(1))),
               (65534, 4, (0, 65525)), None)
        yield ("em22 max hol byte", module(bss_op(HOL, 65526, b1, number(1))),
               (65534, 4, (0, 65525)), None)
        yield ("em22 max bss word", module(bss_op(BSS, 65526, bw, number(1))),
               (65534, 4, (0, 32762)), None)
        # Odd initialized BSS followed by aligned BSS/HOL inserts 1 zero pad byte.
        yield ("em22 align bss",
               module(bss_op(BSS, 1, b1, number(1)) + bss_op(BSS, 65524, bw, number(1))),
               (65534, 6, (0, 32761)), None)
        yield ("em22 align hol",
               module(bss_op(BSS, 1, b1, number(1)) + bss_op(HOL, 65524, bw, number(1))),
               (65534, 6, (0, 32761)), None)
        # Uninitialized 1-byte BSS emits 1 word (2 bytes) and accounts 2 bytes.
        yield ("em22 uninit round", module(bss_op(BSS, 1, b1, number(0))),
               (10, 3, (1, 1)), None)
        # One byte beyond EM22 max (65535 pads to 65536) and direct 65536 overflow
        # must refuse before writing an image.
        yield ("em22 one over bss", module(bss_op(BSS, 65527, b1, number(1))),
               None, b"Maximum data area size exceeded")
        yield ("em22 one over hol", module(bss_op(HOL, 65527, b1, number(1))),
               None, b"Maximum data area size exceeded")
        yield ("em22 one over con",
               module(bss_op(BSS, 65526, bw, number(1)) + bytes([CON]) + b1 + bytes([CEND])),
               None, b"Maximum data area size exceeded")
        yield ("em22 over bss", module(bss_op(BSS, 65528, b1, number(1))),
               None, b"Maximum data area size exceeded")
        yield ("em22 over align",
               module(bss_op(BSS, 1, b1, number(1)) + bss_op(BSS, 65526, bw, number(1))),
               None, b"Maximum data area size exceeded")
        yield ("em22 over uninit", module(bss_op(BSS, 65527, b1, number(0))),
               None, b"Maximum data area size exceeded")
    else:
        # EM44 max SZDATA = 4294967292 (0xFFFFFFFC) via compact repeat descriptors.
        half1 = 0x7FFFFFFC  # 2147483644
        half2 = 0x7FFFFFF8  # 2147483640; 8 + half1 + half2 = 0xFFFFFFFC
        yield ("em44 max bss",
               module(bss_op(BSS, half1, bw, number(1))
                      + bss_op(BSS, half2, bw, number(1))),
               (0xFFFFFFFC, 6, (0, half2 // 4 - 1)), None)
        yield ("em44 max hol",
               module(bss_op(HOL, half1, bw, number(1))
                      + bss_op(HOL, half2, bw, number(1))),
               (0xFFFFFFFC, 6, (0, half2 // 4 - 1)), None)
        # Odd initialized BSS followed by 4-byte BSS/HOL inserts 3 pad bytes.
        yield ("em44 align bss",
               module(bss_op(BSS, 1, b1, number(1)) + bss_op(BSS, 8, bw, number(1))),
               (20, 6, (0, 1)), None)
        yield ("em44 align hol",
               module(bss_op(BSS, 1, b1, number(1)) + bss_op(HOL, 8, bw, number(1))),
               (20, 6, (0, 1)), None)
        # One byte beyond EM44 max (0xFFFFFFFD pads to 0x100000000) and direct
        # 0x100000000 overflow must refuse before writing an image.
        yield ("em44 one over bss",
               module(bss_op(BSS, half1, bw, number(1))
                      + bss_op(BSS, half2, bw, number(1))
                      + bss_op(BSS, 1, b1, number(1))),
               None, b"Maximum data area size exceeded")
        yield ("em44 one over hol",
               module(bss_op(HOL, half1, bw, number(1))
                      + bss_op(HOL, half2, bw, number(1))
                      + bss_op(HOL, 1, b1, number(1))),
               None, b"Maximum data area size exceeded")
        yield ("em44 one over con",
               module(bss_op(BSS, half1, bw, number(1))
                      + bss_op(BSS, half2, bw, number(1))
                      + bytes([CON]) + b1 + bytes([CEND])),
               None, b"Maximum data area size exceeded")
        yield ("em44 over bss",
               module(bss_op(BSS, half1, bw, number(1))
                      + bss_op(BSS, half2, bw, number(1))
                      + bss_op(BSS, 4, b1, number(1))),
               None, b"Maximum data area size exceeded")
        yield ("em44 over align",
               module(bss_op(BSS, 1, b1, number(1))
                      + bss_op(BSS, half2, bw, number(1))
                      + bss_op(BSS, half1, bw, number(1))),
               None, b"Maximum data area size exceeded")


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
                ok = result.returncode > 0 and diagnostic in result.stderr and not output.exists()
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
        for name, data, expected, diagnostic in assembler_bss_cases(word):
            path.write_bytes(data)
            output.unlink(missing_ok=True)
            result = subprocess.run([tool, "-o", output, path], capture_output=True, timeout=10)
            if diagnostic:
                ok = result.returncode > 0 and diagnostic in result.stderr and not output.exists()
            else:
                ok = result.returncode == 0 and output.exists()
                if ok:
                    info = decode_loadfile(output.read_bytes())
                    exp_szdata, exp_ndata, exp_last = expected
                    ok = (info["szdata"] == exp_szdata
                          and info["materialized"] == exp_szdata
                          and info["ndata"] == exp_ndata
                          and (exp_last is None or info["records"][-1] == exp_last))
            if not ok:
                raise SystemExit(f"{tool} word {word} {name}: exit {result.returncode}, "
                                 f"expected {diagnostic or expected!r}, error {result.stderr[-180:]!r}")
            count += 1
    print(f"{tool}: {count} EM22, EM44 and EM44W assembler cases passed")


def check_assembler_offsets(probe, work):
    cases = {
        "text-size": b"Code size exceeds host file offset range",
        "text-offset": b"Text file exceeds host file offset range",
        "data-offset": b"Data file exceeds host file offset range",
        "padding": b"Padded code size exceeds host file offset range",
        "archive-eof": None,
    }
    for case, diagnostic in cases.items():
        result = subprocess.run([probe, case], cwd=work, capture_output=True, timeout=10)
        if diagnostic:
            ok = result.returncode == 1 and diagnostic in result.stderr
        else:
            ok = result.returncode == 0 and not result.stderr
        if not ok or (work / "overflow.out").exists():
            raise SystemExit(f"{probe} {case}: exit {result.returncode}, error {result.stderr!r}")
    print(f"{probe}: {len(cases)} assembler offset cases passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", type=Path, default=Path(".obj"))
    parser.add_argument("--offset-probe", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "input.em"
        check(args.obj / "mach/z80/+cg/cg", 2, path)
        check(args.obj / "mach/6500/+cg/cg", 2, path, b" ")
        check(args.obj / "plat/linux386/+ncg/ncg", 4, path)
        check_assembler(args.obj / "util/ass/+ass/ass", path)
        if args.offset_probe is not None:
            check_assembler_offsets(args.offset_probe.resolve(), path.parent)
