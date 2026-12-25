#!/usr/bin/env python3
"""Exercise ACK image writers at unsigned address and file boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MODELS = {"lp64": (8, 8), "llp64": (4, 8), "wasm32": (4, 4)}


def rom(endrom, payload):
    """Put .data in RAM and give its initial contents a separate flash address."""
    strings = b"endrom\0"
    n = len(payload)
    header = struct.pack("<6H2I", 0x202, 0, 0, 3, 0, 1, n, len(strings))
    sections = b"".join(struct.pack("<5I", base, size, 80, size, 1)
                        for base, size in ((0, 0), (0, 0), (0x20000000, n)))
    symbol = struct.pack("<IHHI", 80 + n + 12, 0x81, 0, endrom)
    return header + sections + payload + symbol + strings


def ihex(address, payload):
    def record(offset, kind, data):
        body = struct.pack(">BHB", len(data), offset, kind) + data
        return b":" + body.hex().upper().encode() + b"%02X\n" % (-sum(body) & 255)

    records = []
    upper = None
    while payload:
        if upper != address >> 16:
            upper = address >> 16
            records.append(record(0, 4, struct.pack(">H", upper)))
        offset = address & 65535
        n = min(16, len(payload), 65536 - offset)
        records.append(record(offset, 0, payload[:n]))
        payload = payload[n:]
        address += n
    return b"".join(records) + b":00000001FF\n"


def uf2(address, payload):
    blocks = []
    chunks = [payload[i:i + 256] for i in range(0, len(payload), 256)]
    for index, data in enumerate(chunks):
        header = struct.pack("<8I", 0x0a324655, 0x9e5d5157, 0x2000,
                             address + 256 * index, 256, index, len(chunks), 0xe48bff56)
        blocks.append(header + data.ljust(476, b"\0") + struct.pack("<I", 0x0ab16f30))
    return b"".join(blocks)


def exercise(work, command, fmt):
    checks = {}

    def run(label, base, data, *, expected=None, error=None, options=("-r",)):
        (work / "rom.out").write_bytes(data)
        dest = work / "image"
        dest.write_bytes(b"unchanged")
        result = subprocess.run([*command, "-b", hex(base), *options, "rom.out", "image"],
                                cwd=work, timeout=30, capture_output=True, text=True)
        output = dest.read_bytes()
        if error:
            if (result.returncode != 1 or result.stderr.splitlines() != [f"aout2{fmt}: {error}"]
                    or result.stdout or output != b"unchanged"):
                raise ValueError(f"{label}: expected refusal before writing, got {result}")
            checks[label] = error
        else:
            if fmt == "hex":
                output = output.replace(b"\r\n", b"\n")
            if result.returncode or result.stdout or output != expected:
                raise ValueError(f"{label}: incorrect {fmt} output {output[:64]!r}, {result}")
            checks[label] = hashlib.sha256(output).hexdigest()

    data = bytes(range(256))
    encode = {"bin": lambda addr, payload: payload, "uf2": uf2, "hex": ihex}[fmt]
    base = 0xffffff00
    run("last-page", base, rom(base, data), expected=encode(base, data))
    run("overflow", base, rom(base, data + b"X"), error="rom.out: image exceeds 32-bit addresses")
    run("negative-base", -1, rom(0xffffffff, b"X"), error="bad number '-0x1'")
    run("large-base", 1 << 32, rom(0xffffffff, b"X"), error="bad number '0x100000000'")
    run("missing-symbol", base, rom(base, data).replace(b"endrom", b"absent"),
        error="rom.out: no endrom symbol (is libend linked?)")
    run("last-address", base, rom(0xffffffff, b"X"), expected=encode(base, bytes(255) + b"X"))
    if fmt == "uf2":
        # Both inputs fit, but only the aligned one leaves room for padding.
        start = 0xfffffe00
        run("two-blocks", start, rom(start, data + b"X"), expected=uf2(start, data + b"X"))
        run("two-blocks-overflow", start + 1, rom(start + 1, data + b"X"),
            error="padded image exceeds 32-bit addresses")
        run("negative-family", base, rom(base, data), options=("-r", "-f", "-1"),
            error="bad number '-1'")
        run("padding", base + 1, rom(base + 1, b"X"), error="padded image exceeds 32-bit addresses")
        run("large-family", base, rom(base, data), options=("-r", "-f", "0x100000000"),
            error="bad number '0x100000000'")
    if fmt == "hex":
        run("window", 0x7ffffffd, rom(0x7ffffffd, data), expected=ihex(0x7ffffffd, data))
    bad = bytearray(rom(base, data))
    struct.pack_into("<I", bad, 68, 0xffffffff)
    run("section-end", base, bad, error="rom.out: section 2 past end of file")
    bad = bytearray(rom(base, data))
    struct.pack_into("<I", bad, 12, 0xffffffff)
    run("table-end", base, bad, error="rom.out: truncated")
    # The three emitted bytes occupy [80, 83). Moving either end by one
    # would copy part of a section header or symbol into the image.
    for label, offset in (("section-header", 79), ("symbol-table", 81)):
        bad = bytearray(rom(base, b"ACK"))
        struct.pack_into("<I", bad, 68, offset)
        run(label, base, bad, error="rom.out: invalid section 2 file layout")
    # A valid text byte must not hide two bytes in a zero-size data section.
    bad = bytearray(rom(base + 1, b"ACK"))
    struct.pack_into("<4I", bad, 20, base, 1, 80, 1)
    struct.pack_into("<3I", bad, 64, 0, 81, 2)
    run("zero-size", base, bad, error="rom.out: invalid section 2 file layout")
    # Uninitialised data has no flash placement, even at a distant endrom.
    start = 0xfffffe00
    text = bytearray(rom(start + 257, b"A"))
    struct.pack_into("<4I", text, 20, start, 1, 80, 1)
    struct.pack_into("<2I", text, 68, 81, 0)
    run("text-only", start, text, expected=encode(start, b"A"))
    empty = bytearray(rom(base, b""))
    struct.pack_into("<2I", empty, 60, base, 4)
    run("empty-rom", base, empty, error="rom.out: nothing to emit")
    run("zero-fill", base, empty, options=(), expected=encode(base, bytes(4)))
    # A flat image also carries the uninitialised tail of a section.
    flat = bytearray(rom(base, b"ACK"))
    struct.pack_into("<II", flat, 60, 0x20000000, 256)
    run("flat", 0x20000000, flat, options=(), expected=encode(0x20000000, b"ACK" + bytes(253)))
    struct.pack_into("<II", flat, 60, base, 257)
    run("flat-tail", base, flat, options=(), error="rom.out: image exceeds 32-bit addresses")
    struct.pack_into("<H", flat, 4, 0x10)
    run("wide", base, flat, options=(), error="rom.out: wide object not supported")
    return checks


def rom6500(sections):
    """Use the declared 6500 section order, including a separate data copy."""
    offset = 20 + 20 * len(sections)
    header = struct.pack("<6H2I", 0x202, 0, 0, len(sections), 0, 0,
                         sum(len(data) for _, data in sections), 0)
    table, contents = [], []
    for address, data in sections:
        table.append(struct.pack("<5I", address, len(data), offset, len(data), 1))
        contents.append(data)
        offset += len(data)
    return header + b"".join(table + contents)


def hex6500(parts):
    records = []
    for address, data in parts:
        for offset in range(0, len(data), 16):
            chunk = data[offset:offset + 16]
            record = struct.pack(">BHB", len(chunk), address + offset, 0) + chunk
            records.append(b":" + record.hex().upper().encode()
                           + b"%02X\n" % (-sum(record) & 255))
    return b"".join(records) + b":00000001FF\n"


def exercise6500(work, command):
    checks = {}

    def run(label, options, *, data=None, expected=None, error=None):
        if data is None:
            data = rom6500([(0x8000, b"\xea")] + [(0, b"")] * 4)
        (work / "6500.out").write_bytes(data)
        dest = work / "image6500"
        dest.write_bytes(b"unchanged")
        result = subprocess.run([*command, *options, "6500.out", "image6500"],
                                cwd=work, timeout=30, capture_output=True, text=True)
        output = dest.read_bytes()
        if error:
            lines = result.stderr.splitlines()
            if (result.returncode != 1 or len(lines) != 1
                    or not lines[0].endswith(": " + error)
                    or result.stdout or output != b"unchanged"):
                raise ValueError(f"{label}: expected refusal before writing, got {result}")
            checks[label] = error
        else:
            if "-x" in options:
                output = output.replace(b"\r\n", b"\n")
                for line in output.splitlines():
                    record = bytes.fromhex(line[1:].decode("ascii"))
                    if not line.startswith(b":") or len(record) != record[0] + 5 or sum(record) & 255:
                        raise ValueError(f"{label}: invalid Intel HEX record {line!r}")
            if result.returncode or result.stdout or result.stderr or output != expected:
                raise ValueError(f"{label}: incorrect 6500 output {output[:64]!r}, {result}")
            checks[label] = hashlib.sha256(output).hexdigest()

    run("default-binary", (), expected=b"\xea" + bytes(0x7fff))
    run("default-hex", ("-x",), expected=b":01800000EA95\n:00000001FF\n")
    for name, value in (("decimal", "32768"), ("octal", "0100000"),
                        ("hexadecimal", "0x8000"), ("positive-sign", "+32768"),
                        ("positive-hex", "+0x8000"), ("leading-space-hex", " \t+0X8000")):
        run(name, ("-b", value, "-l", value), expected=b"\xea" + bytes(0x7fff))
    payload = bytes(range(33))
    for label, base in (("unaligned", 0x8123), ("page-crossing", 0x80f8)):
        data = rom6500([(base, payload)] + [(0, b"")] * 4)
        options = ("-b", hex(base), "-l", "64")
        run(label + "-binary", options, data=data, expected=payload + bytes(31))
        run(label + "-hex", (*options, "-x"), data=data, expected=hex6500([(base, payload)]))
    last = rom6500([(0xffff, b"\xea")] + [(0, b"")] * 4)
    run("full-address-space", ("-b", "0", "-l", "65536"), data=last,
        expected=bytes(65535) + b"\xea")
    run("full-address-space-hex", ("-b", "0", "-l", "65536", "-x"), data=last,
        expected=hex6500([(0xffff, b"\xea")]))
    run("last-address", ("-b", "65535", "-l", "1"), data=last, expected=b"\xea")
    run("last-address-hex", ("-b", "65535", "-l", "1", "-x"), data=last,
        expected=hex6500([(0xffff, b"\xea")]))
    # .data's RAM address is deliberately outside ROM. The empty .datacopy
    # section gives its ROM destination; gaps and reset vectors remain distinct.
    parts = [(0x8000, b"\xea"), (0x8003, b"ACK"), (0x8081, b"data"),
             (0xfffa, b"\x00\x80\x00\x80\x00\x80")]
    image = bytearray(0x8000)
    for address, data in parts:
        image[address - 0x8000:address - 0x8000 + len(data)] = data
    sections = [parts[0], parts[1], (0x0200, b"data"), (0, b""), (0, b""),
                (0, b""), parts[3], (0x8081, b"")]
    run("data-copy-and-vectors", (), data=rom6500(sections), expected=bytes(image))
    run("data-copy-and-vectors-hex", ("-x",), data=rom6500(sections), expected=hex6500(parts))
    for option in ("-b", "-l"):
        for index, value in enumerate(("0x100008000", "0x100000000", "18446744073709551616",
                                       "-1", " -1", "-18446744073709551615",
                                       "0x8000junk", "0x8000 ", "", "nonsense", "0x", "08",
                                       "0X", "+0x", "+0X", " 0x", " \t+0X")):
            run(f"{option[1]}-bad-number-{index}", (option, value), error=f"bad number '{value}'")
    run("base-outside-6500", ("-b", "65536"), error="bad number '65536'")
    run("size-outside-6500", ("-l", "65537"), error="bad number '65537'")
    for label, options in (("empty-window", ("-l", "0")),
                           ("window-overflow", ("-b", "65535", "-l", "2")),
                           ("default-base-full-size", ("-l", "65536"))):
        run(label, options, error="image window must fit in the 16-bit address space")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=MODELS)
    parser.add_argument("--cc", required=True)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--output", type=Path, default=Path(".obj/host-images.json"))
    args = parser.parse_args()
    wasm = args.model == "wasm32"
    report = dict(model=args.model, runner=platform.platform(), sanitized=args.sanitize,
                  compiler=subprocess.check_output([args.cc, "--version"], text=True).splitlines()[0])
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        model = work / "model.h"
        long_size, ptr_size = MODELS[args.model]
        model.write_text(f'_Static_assert(sizeof(long) == {long_size} && '
                         f'sizeof(void*) == {ptr_size}, "wrong host model");\n', encoding="ascii")
        flags = ["-std=c11", "-O2", "-Ih", "-DNORETURN=_Noreturn", "-include", str(model)]
        if args.sanitize:
            flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
        if wasm:
            flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
        for fmt in ("bin", "hex", "uf2"):
            target = work / ("aout2" + fmt + (".js" if wasm else ".exe"))
            subprocess.run([args.cc, *flags, f"util/amisc/aout2{fmt}.c", "util/amisc/aimage.c",
                            "-o", str(target)], cwd=ROOT, check=True, timeout=180)
            report[fmt] = exercise(work, ["node", str(target)] if wasm else [str(target)], fmt)
            print(f"{args.model}: aout2{fmt} passed {len(report[fmt])} cases")
        target = work / ("a65lod" + (".js" if wasm else ".exe"))
        subprocess.run([args.cc, *flags, "-Imodules/src/object", "util/amisc/a65lod.c",
                        "modules/src/object/rd.c", "modules/src/object/rd_bytes.c",
                        "-o", str(target)], cwd=ROOT, check=True, timeout=180)
        report["6500"] = exercise6500(work, ["node", str(target)] if wasm else [str(target)])
        print(f"{args.model}: a65lod passed {len(report['6500'])} cases")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
