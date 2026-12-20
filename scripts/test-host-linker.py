#!/usr/bin/env python3
"""Compare in-memory and file-backed ACK links with independently packed output."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"lp64": (8, 8), "llp64": (4, 8), "wasm32": (4, 4)}
DELTA = 0x12345678


def encode(payload, relocs, delta, *, linked=False, option="", keep_symbol=False, base=0):
    """One classic section, two locals, an absolute global and a section name."""
    strip = option == "-s"
    retain = option in ("-c", "-r")
    strings = b"" if strip else b"local\0abs\0"
    # A retained global is the third symbol after the two locals.
    # Folded absolute references point one past the symbol table.
    symbol = 2 if keep_symbol else 4 if linked else 3
    records = b"".join(struct.pack("<HHHI", kind, 2, symbol, addr)
                       for kind, addr in relocs if not linked or retain)
    start = 40 + len(payload) + len(records) + 4 * 12
    section = (0, 0x102, 0, 0)
    symbols = [(0, 0x202, 42, 0), (start, 2, 0, 3), (start + 6, 0x81, 0, delta)]
    symbols.insert(3 if linked else 0, section)
    names = b"" if strip else b"".join(struct.pack("<IHHI", *symbol) for symbol in symbols)
    return (struct.pack("<6H2I", 0x202, 0, 0, 1, len(records) // 10, len(names) // 12,
                        len(payload), len(strings))
            + struct.pack("<5I", base, len(payload), 40, len(payload), 0 if option == "-r" else 1)
            + payload + records + names + strings)


def fixtures():
    # The BIGMACHINE module arena is 64 KiB. The symbol tables leave room
    # for a 32 KiB power-of-two block, but not a 64 KiB block. Include a
    # short final read and more than one batch of 64 relocations.
    for size in (1024, 131075):
        src = bytearray(b"\xa5" * size)
        dst = src.copy()
        records = []
        for pos in list(range(1, 561, 8)) + list(range(32767, size - 3, 32768)):
            records.append((3, pos))
            struct.pack_into("<I", src, pos, 0x7fffffff)
            struct.pack_into("<I", dst, pos, 0x7fffffff + DELTA)
        yield "word-" + str(size), src, dst, records, DELTA

    # A PowerPC addis/addi pair needs all seven following bytes. The low
    # half starts negative, so the original high half includes a carry.
    src = bytearray(65543)
    dst = src.copy()
    pos = 65535
    struct.pack_into("<II", src, pos, 0x3c008001, 0x3800ffff)
    value = (0x8000ffff + DELTA) & 0xffffffff
    struct.pack_into("<II", dst, pos, 0x3c000000 | ((value + 0x8000) >> 16),
                     0x38000000 | (value & 0xffff))
    yield "powerpc", src, dst, [(4, pos)], DELTA

    # Negative MIPS branch addend, encoded in words, with the opcode kept.
    src = bytearray(65539)
    dst = src.copy()
    struct.pack_into("<I", src, pos, 0x1000ffff)
    struct.pack_into("<I", dst, pos, 0x10000000 | (((DELTA - 4) >> 2) & 0xffff))
    yield "mips", src, dst, [(7, pos)], DELTA

    # A branch can end the section. Only addis pairs have a second word.
    src = bytearray(65536)
    dst = src.copy()
    struct.pack_into("<I", src, 65532, 0x48000001)
    struct.pack_into("<I", dst, 65532, 0x48000009)
    yield "powerpc-branch", src, dst, [(4, 65532)], 8

    # Both AVR instructions refer to abs-2 (byte 6). From PC+2, the
    # displacements are two words for RJMP and one word for BRNE.
    src = struct.pack("<HHI", 0xcfff, 0xf7f9, 0)
    dst = struct.pack("<HHI", 0xc002, 0xf409, 0)
    yield "avr", src, dst, [(11, 0), (12, 2)], 8

    # Thumb BL to an external function with its state bit set. The
    # addend is -4, so the final offset is +4 MiB and J2 must clear.
    src = struct.pack("<HHI", 0xf7ff, 0xfffe, 0)
    dst = struct.pack("<HHI", 0xf000, 0xf000, 0)
    yield "thumb-bl", src, dst, [(20 | 0x2000, 0)], 0x400005

    # ARM BL carries a -8 byte pipeline addend. The largest positive
    # displacement has all 23 nonsign bits set and preserves the opcode.
    yield "arm-bl", struct.pack("<I", 0xebfffffe), struct.pack("<I", 0xeb7fffff), [
        (23 | 0x2000, 0)], 0x02000004

    # VideoCore IV load at a block boundary, signed byte displacement -4.
    src = bytearray(65540)
    dst = src.copy()
    struct.pack_into("<HI", src, 65534, 0xe700, 0xfffffffc)
    struct.pack_into("<HI", dst, 65534, 0xe700, 0xf8000004)
    yield "vc4-load", src, dst, [(6, 65534)], 8

    # BL splits the 27-bit word displacement over two halfwords. The
    # conditional branch has 23 bits. Both start at -1 word and end at +3.
    src = struct.pack("<4H", 0x9fff, 0xffff, 0x907f, 0xffff)
    dst = struct.pack("<4H", 0x9080, 3, 0x9000, 3)
    yield "vc4-branches", src, dst, [(6, 0), (6, 4)], 8


def check(args, work, report):
    long_size, pointer_size = MODELS[args.model]
    (work / "local.h").write_text(
        '#define BIGMACHINE 1\n'
        f'_Static_assert(sizeof(long) == {long_size} && sizeof(void*) == {pointer_size}, '
        '"unexpected host model");\n', encoding="ascii")
    flags = ["-std=gnu11", "-O1", "-include", "tests/host/seek-failure.h",
             "-DNORETURN=_Noreturn", "-DUNREACHABLE_CODE=abort()",
             "-I" + str(work), "-Ih", "-Iutil/led", "-Imodules/src/object"]
    if args.sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    wasm = args.model == "wasm32"
    if wasm:
        flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
    target = work / ("led.js" if wasm else "led.exe")
    sources = sorted(p for p in (ROOT / "util/led").glob("*.c") if p.name != "main.c")
    sources += sorted((ROOT / "modules/src/object").glob("*.c"))
    subprocess.run([args.cc, *flags, "tests/host/led.c", "tests/host/seek-failure.c", *sources, "-o", target],
                   cwd=ROOT, check=True, timeout=180)
    command = ["node", target] if wasm else [target]
    for name, src, dst, records, delta in fixtures():
        (work / "input.o").write_bytes(encode(src, records, delta))
        for option in ("", "-s", "-c", "-r"):
            keep = option == "-r" and name in ("avr", "thumb-bl", "arm-bl")
            expected = encode(src if keep else dst, records, delta, linked=True, option=option,
                              keep_symbol=keep)
            for mode in ("memory", "stream"):
                label = f"{name}/{option or 'default'}/{mode}"
                flags = ["--stream"] if mode == "stream" else []
                if option:
                    flags.append(option)
                link(command, flags, "input.o", expected, label, work, report)
                if option == "-r":
                    # Only -r promises an object that can itself be linked.
                    (work / "linked.o").replace(work / "partial.o")
                    final = encode(dst, records, delta, linked=True, option="-s")
                    link(command, [*flags[:-1], "-s"], "partial.o", final,
                         f"{name}/relink/{mode}", work, report)

    # Test final bases that do not fit in the instruction field. A high
    # address is legal when the displacement itself fits.
    arm = [(23 | 0x2000, 0)]
    for mode in ("memory", "stream"):
        flags = ["--stream"] if mode == "stream" else []
        for case, base, value, expected in (
                ("min", 0x02000000, 8, 0xeb800000),
                ("high", 0x80000000, 0x80000008, 0xeb000000),
                ("negative", 0x02000000, 4, "outside +/-32 MB"),
                ("positive", 0, 0x02000008, "outside +/-32 MB"),
                ("misaligned", 0, 9, "invalid ARM branch relocation")):
            source = struct.pack("<I", 0xebfffffe)
            (work / "input.o").write_bytes(encode(source, arm, value))
            prefix = f"arm-{case}"
            partial = encode(source, arm, value, linked=True, option="-r", keep_symbol=True)
            link(command, [*flags, "-r"], "input.o", partial, f"{prefix}/-r/{mode}", work, report)
            (work / "linked.o").replace(work / "partial.o")
            if isinstance(expected, int):
                expected = encode(struct.pack("<I", expected), arm, value, linked=True,
                                  option="-s", base=base)
            for input_name in ("input.o", "partial.o"):
                link(command, [*flags, "-s", f"-b0:{base:#x}"], input_name, expected,
                     f"{prefix}/{input_name}/{mode}", work, report)

    check_input_seeks(command, work, report)


def check_input_seeks(command, work, report):
    payload = b"abcdefgh"
    definition = encode(payload, [], DELTA)
    reference = bytearray(definition)
    struct.pack_into("<H", reference, 40 + len(payload) + 3 * 12 + 4, 0x80)
    struct.pack_into("<I", reference, 40 + len(payload) + 3 * 12 + 8, 0)
    (work / "input.o").write_bytes(definition)
    (work / "reference.o").write_bytes(reference)

    def archive_member(name, content):
        # Archive header size is stored as high and low 16-bit words.
        return struct.pack("<14s8xHH", name, 0, len(content)) + content

    # Keep the archive seek distinct from section seeks in the plain object.
    strings = b"abs\0".ljust(84, b"\0")
    member_offset = 2 + 26 + 16 + len(strings)
    index = struct.pack("<4I", 1, 0, member_offset, len(strings)) + strings
    (work / "member.a").write_bytes(
        struct.pack("<H", 0o177454) + archive_member(b"__.SYMDEF", index)
        + archive_member(b"member.o", definition))

    output = work / "linked.o"
    for mode, flags in (("memory", []), ("stream", ["--stream"]),
                        ("overlay", ["-O0:128:65536"])):
        for source, inputs, offset in (("input.o", ["input.o"], 0),
                                       ("member.a", ["reference.o", "member.a"], member_offset)):
            label = f"input-seek/{source}/{mode}"
            args = [*command, *flags, "-o", output.name, *inputs]
            control = subprocess.run(args, cwd=work, capture_output=True, timeout=30)
            if control.returncode or not output.is_file():
                raise ValueError(f"{label}: expected a successful link, got {control}")
            output.unlink()
            result = subprocess.run(args, cwd=work, capture_output=True, timeout=30,
                                    env=dict(os.environ, ACK_TEST_FAIL_SEEK=str(offset)))
            diagnostic = f"{source}: cannot seek to offset {offset}".encode()
            if (result.returncode != 1 or result.stdout or output.exists()
                    or diagnostic not in result.stderr):
                raise ValueError(f"{label}: expected {diagnostic!r}, got {result}")
            report["refusals"].append(label)


def link(command, flags, source, expected, label, work, report):
    output = work / "linked.o"
    output.unlink(missing_ok=True)
    result = subprocess.run([*command, *flags, "-o", output.name, source],
                            cwd=work, capture_output=True, timeout=30)
    if isinstance(expected, str):
        if result.returncode != 1 or result.stdout or expected.encode() not in result.stderr:
            raise ValueError(f"{label}: expected {expected!r}, got {result}")
        report["refusals"].append(label)
        return
    if result.returncode or result.stdout or result.stderr:
        raise ValueError(f"{label}: {result}")
    data = output.read_bytes()
    report["links"][label] = hashlib.sha256(data).hexdigest()
    if data != expected:
        offset = next((i for i, (a, b) in enumerate(zip(data, expected)) if a != b),
                      min(len(data), len(expected)))
        raise ValueError(f"{label} at byte {offset}: {data[offset:offset+8].hex()}"
                         f" != {expected[offset:offset+8].hex()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=MODELS)
    parser.add_argument("--cc", required=True)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--output", type=Path, default=Path(".obj/host-linker.json"))
    args = parser.parse_args()
    report = dict(model=args.model, runner=platform.platform(), sanitized=args.sanitize,
                  compiler=subprocess.check_output([args.cc, "--version"], text=True).splitlines()[0],
                  passed=False, links={}, refusals=[])
    try:
        with tempfile.TemporaryDirectory() as work:
            check(args, Path(work).resolve(), report)
        report["passed"] = True
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{args.model}: {len(report['links'])} byte-exact links and {len(report['refusals'])} refusals passed")


if __name__ == "__main__":
    main()
