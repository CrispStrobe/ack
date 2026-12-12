#!/usr/bin/env python3
"""Compare in-memory and file-backed ACK links with independently packed output."""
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
DELTA = 0x12345678


def encode(payload, relocs, *, linked=False, option=""):
    """One classic section, two locals, an absolute global and a section name."""
    strip = option == "-s"
    retain = option in ("-c", "-r")
    strings = b"" if strip else b"local\0abs\0"
    # A resolved absolute refers one past the last symbol in retained records.
    records = b"".join(struct.pack("<HHHI", kind, 2, 4 if linked else 3, addr)
                       for kind, addr in relocs if not linked or retain)
    start = 40 + len(payload) + len(records) + 4 * 12
    section = (0, 0x102, 0, 0)
    symbols = [(0, 0x202, 42, 0), (start, 2, 0, 3), (start + 6, 0x81, 0, DELTA)]
    symbols.insert(3 if linked else 0, section)
    names = b"" if strip else b"".join(struct.pack("<IHHI", *symbol) for symbol in symbols)
    return (struct.pack("<6H2I", 0x202, 0, 0, 1, len(records) // 10, len(names) // 12,
                        len(payload), len(strings))
            + struct.pack("<5I", 0, len(payload), 40, len(payload), 0 if option == "-r" else 1)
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
        yield "word-" + str(size), src, dst, records

    # A PowerPC addis/addi pair needs all seven following bytes. The low
    # half starts negative, so the original high half includes a carry.
    src = bytearray(65543)
    dst = src.copy()
    pos = 65535
    struct.pack_into("<II", src, pos, 0x3c008001, 0x3800ffff)
    value = (0x8000ffff + DELTA) & 0xffffffff
    struct.pack_into("<II", dst, pos, 0x3c000000 | ((value + 0x8000) >> 16),
                     0x38000000 | (value & 0xffff))
    yield "powerpc", src, dst, [(4, pos)]

    # Negative MIPS branch addend, encoded in words, with the opcode kept.
    src = bytearray(65539)
    dst = src.copy()
    struct.pack_into("<I", src, pos, 0x1000ffff)
    struct.pack_into("<I", dst, pos, 0x10000000 | (((DELTA - 4) >> 2) & 0xffff))
    yield "mips", src, dst, [(7, pos)]


def check(args, work, report):
    long_size, pointer_size = MODELS[args.model]
    (work / "local.h").write_text(
        '#define BIGMACHINE 1\n'
        f'_Static_assert(sizeof(long) == {long_size} && sizeof(void*) == {pointer_size}, '
        '"unexpected host model");\n', encoding="ascii")
    flags = ["-std=gnu11", "-O1", "-DNORETURN=_Noreturn", "-DUNREACHABLE_CODE=abort()",
             "-I" + str(work), "-Ih", "-Iutil/led", "-Imodules/src/object"]
    if args.sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    wasm = args.model == "wasm32"
    if wasm:
        flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
    target = work / ("led.js" if wasm else "led.exe")
    sources = sorted(p for p in (ROOT / "util/led").glob("*.c") if p.name != "main.c")
    sources += sorted((ROOT / "modules/src/object").glob("*.c"))
    subprocess.run([args.cc, *flags, "tests/host/led.c", *sources, "-o", target],
                   cwd=ROOT, check=True, timeout=180)
    command = ["node", target] if wasm else [target]
    for name, src, dst, records in fixtures():
        (work / "input.o").write_bytes(encode(src, records))
        for option in ("", "-s", "-c", "-r"):
            expected = encode(dst, records, linked=True, option=option)
            for mode in ("memory", "stream"):
                output = work / "linked.o"
                output.unlink(missing_ok=True)
                flags = ["--stream"] if mode == "stream" else []
                if option:
                    flags.append(option)
                result = subprocess.run([*command, *flags, "-o", output.name, "input.o"],
                                        cwd=work, capture_output=True, timeout=30)
                label = f"{name}/{option or 'default'}/{mode}"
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
                  passed=False, links={})
    try:
        with tempfile.TemporaryDirectory() as work:
            check(args, Path(work).resolve(), report)
        report["passed"] = True
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{args.model}: {len(report['links'])} byte-exact links passed")


if __name__ == "__main__":
    main()
