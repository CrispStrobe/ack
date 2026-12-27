#!/usr/bin/env python3
"""Check ELF32 conversion with independent bytes and bounded ACK fixtures."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MODELS = {"lp64": (8, 8), "llp64": (4, 8), "wasm32": (4, 4)}
UNCHANGED = b"existing executable\x00\xff"
MAX_OUTPUT = 200000


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def ack_object(sections, *, magic=0x202, stamp=0, flags=0):
    """Encode (address, memory size, initial bytes, alignment) on disk."""
    offset = 20 + 20 * len(sections)
    total = sum(len(data) for _, _, data, _ in sections)
    if total > 65536:
        raise ValueError("fixture payload exceeds the test's size bound")
    header = struct.pack("<6H2I", magic, stamp, flags, len(sections), 0, 0, total, 0)
    table, contents = [], []
    for base, size, data, alignment in sections:
        table.append(struct.pack("<5I", base, size, offset, len(data), alignment))
        contents.append(data)
        offset += len(data)
    return header + b"".join(table + contents)


def flat(payload=b"ACK", base=0x100, *, tail=0, bss=0, end=False):
    size = len(payload) + tail
    sections = [(base, size, payload, 1), (base + size, 0, b"", 1),
                (base + size, 0, b"", 1), (base + size, bss, b"", 1)]
    if end:
        sections.append((base + size + bss, 0, b"", 1))
    return sections


def named_object(sections):
    """Append one null symbol and one global TEXT symbol named entry."""
    data = bytearray(ack_object(sections))
    struct.pack_into("<H", data, 10, 2)
    struct.pack_into("<I", data, 16, 6)
    name = len(data) + 24
    return (bytes(data) + bytes(12)
            + struct.pack("<IHHI", name, 0x82, 0, sections[0][0]) + b"entry\0")


def elf_bytes(sections, *, big=False, abi=3, machine=3, flags=0, symbols=False, split=False):
    """Describe the ELF32 file from addresses, not converter implementation types.

    The first segment starts at the page containing the entry point and
    includes the ELF and program headers. Initialized section gaps are zero;
    BSS occupies memory only, rounded to its declared alignment. The optional
    symbol fixture is a null symbol followed by the global TEXT symbol entry.
    """
    entry = sections[0][0]
    alignment = 4096 if split else 8192
    page = entry // alignment * alignment
    code = entry - page
    file_size = sections[3][0] - page
    bss_size, bss_alignment = sections[3][1], sections[3][3]
    rounded_bss = ((bss_size + bss_alignment - 1) // bss_alignment) * bss_alignment
    memory_size = file_size + rounded_bss
    header_size = 148 if split else 84
    if not header_size <= code <= file_size <= MAX_OUTPUT:
        raise ValueError("oracle output exceeds its bounded ELF layout")
    if not 0 <= memory_size <= 0xffffffff or page + memory_size > 1 << 32:
        raise ValueError("oracle memory span exceeds ELF32")
    order = ">" if big else "<"
    ident = b"\x7fELF" + bytes((1, 2 if big else 1, 1, abi)) + bytes(8)
    header = ident + struct.pack(order + "HHIIIIIHHHHHH", 2, machine, 1, entry,
                                 52, 0, flags, 52, 32, 3 if split else 1, 40, 0, 0)
    if split:
        data = sections[2][0]
        if data % 4096:
            raise ValueError("the RX and RW mappings must not share a page")
        program = (struct.pack("<8I", 1, 0, page, 0, data - page, data - page, 5, 4096)
                   + struct.pack("<8I", 1, data - page, data, 0, sections[3][0] - data,
                                 sections[3][0] + rounded_bss - data, 6, 4096)
                   + struct.pack("<8I", 0x6474e551, 0, 0, 0, 0, 0, 6, 4))
    else:
        program = struct.pack(order + "8I", 1, 0, page, 0, file_size, memory_size, 7, 0)
    output = bytearray(file_size)
    output[:header_size] = header + program
    for base, _, data, _ in sections[:3]:
        start = base - page
        if not code <= start <= start + len(data) <= file_size:
            raise ValueError("initialized bytes escape oracle segment")
        output[start:start + len(data)] = data
    if symbols:
        strings = b"\0entry\0"
        names = b"\0.text\0.rodata\0.data\0.bss\0.symtab\0.strtab\0.shstrtab\0"
        symbol_table = bytes(16) + struct.pack(order + "IIIBBH", 1, entry, 0, 0x12, 0, 1)
        string_offset = file_size + len(symbol_table)
        name_offset = string_offset + len(strings)
        section_offset = name_offset + len(names)
        struct.pack_into(order + "I", output, 32, section_offset)
        struct.pack_into(order + "HH", output, 48, 8, 7)
        output.extend(symbol_table + strings + names)
        headers = [(0,) * 10]
        for index, name, kind, attributes in ((0, b".text", 1, 6),
                                               (1, b".rodata", 1, 2),
                                               (2, b".data", 1, 3),
                                               (3, b".bss", 8, 3)):
            address, _, _, alignment = sections[index]
            size = sections[index + 1][0] - address if index < 3 else rounded_bss
            headers.append((names.index(name), kind, attributes, address,
                            address - page, size, 0, 0, alignment, 0))
        headers += [(names.index(b".symtab"), 2, 0, 0, file_size, 32, 6, 1, 0, 16),
                    (names.index(b".strtab"), 3, 0, 0, string_offset, len(strings), 0, 0, 0, 0),
                    (names.index(b".shstrtab"), 3, 0, 0, name_offset, len(names), 0, 0, 0, 0)]
        output.extend(b"".join(struct.pack(order + "10I", *header) for header in headers))
    return bytes(output)


def exercise(work, command, *, selected=()):
    checks = {}
    requested, seen = set(selected), set()

    def run(label, options=(), *, sections=None, data=None, expected=None,
            error=None, preserve=True, stream=False):
        seen.add(label)
        if requested and label not in requested:
            return
        if sections is None:
            sections = flat()
        if data is None:
            data = ack_object(sections)
        if expected is None and error is None:
            expected = elf_bytes(sections)
        if expected is not None and len(expected) > MAX_OUTPUT:
            raise ValueError(f"{label}: expected output exceeds the test bound")
        source, dest = work / "input.out", work / "image.elf"
        source.write_bytes(data)
        dest.write_bytes(UNCHANGED)
        arguments = [*command, *options]
        if not stream:
            arguments += ["input.out", "image.elf"]
        result = subprocess.run(arguments, input=data if stream else None,
                                cwd=work, timeout=30, capture_output=True)
        if dest.exists() and dest.stat().st_size > MAX_OUTPUT:
            raise ValueError(f"{label}: converter exceeded the output size bound")
        output = result.stdout if stream else dest.read_bytes() if dest.exists() else None
        stderr = result.stderr.decode("utf-8", errors="replace")
        receipt = {"input_sha256": sha256(data), "input_size": len(data),
                   "options": list(options), "returncode": result.returncode}
        if error is not None:
            lines = stderr.splitlines()
            if (result.returncode != 1 or len(lines) != 1
                    or not lines[0].endswith(": " + error) or result.stdout
                    or (preserve and output != UNCHANGED)
                    or (not preserve and output is not None)):
                raise ValueError(f"{label}: expected {error!r}, preserved={preserve}; "
                                 f"exit={result.returncode}, stderr={stderr!r}, "
                                 f"output={None if output is None else output[:84]!r}")
            receipt.update(error=error, output_preserved=output == UNCHANGED,
                           output_absent=output is None)
        else:
            if result.returncode or stderr or (not stream and result.stdout) or output != expected:
                raise ValueError(f"{label}: exit={result.returncode}, stderr={stderr!r}, "
                                 f"output={None if output is None else output[:84]!r}; "
                                 f"expected={expected[:84]!r}")
            receipt.update(output_sha256=sha256(output), output_size=len(output))
        checks[label] = receipt

    run("four-sections")
    run("five-sections", sections=flat(end=True))
    run("zero-tail-and-bss", sections=flat(tail=7, bss=19))
    run("empty-sections", sections=flat(b""))
    run("header-boundary", sections=flat(base=84))
    run("stdin-stdout", stream=True)
    run("empty-stdin-stdout", sections=flat(b""), stream=True)
    aligned = [(0x101, 2, b"A\xff", 1), (0x108, 3, b"R", 8),
               (0x110, 2, b"D\0", 8), (0x118, 5, b"", 8)]
    run("aligned-sections", sections=aligned)
    run("aligned-five-sections", sections=aligned + [(0x120, 0, b"", 8)])

    # The linux386 driver reserves three headers and starts DATA on a fresh page.
    split = [(0x8048094, 4, b"CODE", 4), (0x8048098, 3, b"ROM", 4),
             (0x8049000, 8, b"data", 4096), (0x8049008, 9, b"", 4)]
    run("i386-split", ("-s",), sections=split, expected=elf_bytes(split, split=True))
    run("i386-split-symbols", ("-s",), data=named_object(split),
        expected=elf_bytes(split, split=True, symbols=True))
    bss_only = split[:2] + [(0x8049000, 0, b"", 4096), (0x8049000, 8193, b"", 4)]
    run("i386-split-bss", ("-s",), sections=bss_only, expected=elf_bytes(bss_only, split=True))
    next_page = [(addr + 4096, size, data, align) for addr, size, data, align in split]
    run("i386-odd-page", ("-s",), sections=next_page, expected=elf_bytes(next_page, split=True))
    run("i386-bad-switch", ("-sx",), sections=split, error="syntax error --- try -h for help")
    run("i386-shared-page", ("-s",), sections=aligned,
        error="linux386 DATA must start on a 4096-byte boundary.")
    run("i386-short-header", ("-s",), sections=[(0x8048093, 4, b"CODE", 1)] + split[1:],
        error="base address too small --- overlaps ELF header")
    for option in ("-b", "-m4", "-a0"):
        run("i386-incompatible" + option, ("-s", option), sections=split,
            error="-s requires little-endian Linux i386.")

    for base in (0x7ffffff0, 0x7fffffff, 0x80000100, 0xfffffff0):
        run(f"high-base-{base:x}", sections=flat(base=base, tail=4, bss=1))
    run("last-address", sections=flat(base=0xfffffffc, bss=1))
    # A large BSS stays a tiny file, including the largest serializable p_memsz.
    run("maximum-memory-span", sections=flat(bss=0xffffffff - 0x103))
    for big, option in ((False, "-l"), (True, "-b")):
        run(f"endian-{option[1]}", (option,), sections=aligned,
            expected=elf_bytes(aligned, big=big))
        run(f"all-header-options-{option[1]}", (option, "-a0xfe", "-m0xff01", "-f0xfedcba98"),
            sections=aligned, expected=elf_bytes(aligned, big=big, abi=0xfe,
                                                machine=0xff01, flags=0xfedcba98))
    run("endian-last-l", ("-b", "-l"))
    run("endian-last-b", ("-l", "-b"), expected=elf_bytes(flat(), big=True))
    for big, option in ((False, "-l"), (True, "-b")):
        run(f"symbol-table-{option[1]}", (option,), data=named_object(aligned),
            expected=elf_bytes(aligned, big=big, symbols=True))
    run("high-symbol-values", data=named_object(flat(base=0x80000100)),
        expected=elf_bytes(flat(base=0x80000100), symbols=True))

    for option, field, bits in (("-a", "abi", 8), ("-m", "machine", 16), ("-f", "flags", 32)):
        maximum = (1 << bits) - 1
        for label, token, value in (("zero", "0", 0), ("decimal", "17", 17),
                                    ("octal", "021", 17), ("hex", "0x11", 17),
                                    ("hex-upper", "0X11", 17),
                                    ("maximum", str(maximum), maximum),
                                    ("maximum-hex", hex(maximum), maximum)):
            run(f"{option[1]}-{label}", (option + token,),
                expected=elf_bytes(flat(), **{field: value}))
        for index, value in enumerate((str(maximum + 1), hex(maximum + 1),
                                       "18446744073709551616", "-1", "-0", "-0x1",
                                       "+1", "+0x1", " 1", "\t1", "17junk", "17 ",
                                       "", "nonsense", "08", "0x", "0X", "+", " ")):
            run(f"{option[1]}-bad-number-{index}", (option + value,),
                error=f"invalid value for {option}: expected an unsigned {bits}-bit integer.")

    for index in range(5):
        for alignment in (0, 3):
            sections = flat(end=True)
            base, size, data, _ = sections[index]
            sections[index] = (base, size, data, alignment)
            run(f"bad-alignment-{index}-{alignment}", sections=sections,
                error=f"section {index} has invalid alignment.")
    for index in range(4):
        sections = flat()
        sections[index] = (0xffffffff, 2, b"", 1)
        if index != 3:
            # Keep the predecessor bounded if its wrapped section endpoints
            # pass follows(): initialized BSS stops it before a huge zero fill.
            sections[3] = (0x103, 1, b"X", 1)
        run(f"section-end-overflow-{index}", sections=sections,
            error=f"section {index} exceeds the 32-bit address space.")
    sections = flat()
    sections[3] = (0x103, 0xffffffff, b"", 1)
    run("bss-end-overflow", sections=sections,
        error="section 3 exceeds the 32-bit address space.")
    # The unrounded section fits exactly; rounding its size would cross 2^32.
    sections = flat()
    sections[3] = (0x105, (1 << 32) - 0x105, b"", 4)
    run("bss-rounded-end-overflow", sections=sections,
        error="aligned bss exceeds the 32-bit address space.")
    run("memory-span-overflow", sections=flat(bss=(1 << 32) - 0x103),
        error="ELF segment memory size exceeds 32 bits.")

    for index in range(5):
        sections = flat(end=True)
        base, _, _, alignment = sections[index]
        sections[index] = (base, 0, b"X", alignment)
        run(f"file-data-exceeds-memory-{index}", sections=sections,
            error=f"section {index} has more file data than memory.")
    sections = flat(bss=1)
    sections[3] = (sections[3][0], 1, b"X", 1)
    run("initialized-bss", sections=sections, error="the bss space contains initialized data.")
    for label, index, error in (
            ("overlapping-rom", 1, "the rom segment must follow the text segment."),
            ("overlapping-data", 2, "the data segment must follow the rom segment."),
            ("overlapping-bss", 3, "the bss segment must follow the data segment.")):
        sections = list(aligned)
        _, size, data, alignment = sections[index]
        sections[index] = (sections[index - 1][0], size, data, alignment)
        run(label, sections=sections, error=error)
    sections = flat(bss=4, end=True)
    sections[4] = (0x103, 0, b"", 1)
    run("overlapping-end", sections=sections, error="end segment must follow bss")
    sections = flat(end=True)
    sections[4] = (0x103, 1, b"", 1)
    run("nonempty-end", sections=sections, error="end segment must be empty")
    run("header-overlap", sections=flat(base=83),
        error="base address too small --- overlaps ELF header")
    run("bad-magic", data=ack_object(flat(), magic=0), error="this isn't an ack object file.")
    run("three-sections", sections=flat()[:3],
        error="the input file must have 4 sections, not 3.")
    run("six-sections", sections=flat(end=True) + [(0x103, 0, b"", 1)],
        error="the input file must have 4 sections, not 6.")
    run("short-header", data=ack_object(flat())[:19], error="failed to read file header.")
    run("short-section-table", data=ack_object(flat())[:85],
        error="failed to read section header 3.")
    run("short-section-data", data=ack_object(flat())[:-1],
        error="failed to read section data.", preserve=False)
    named = named_object(flat())
    run("short-symbol-table", data=named[:-7], error="failed to read symbol table.")
    run("short-string-table", data=named[:-1], error="failed to read symbol table.")
    for index, value in enumerate((1, len(named), 0xffffffff)):
        bad = bytearray(named)
        struct.pack_into("<I", bad, len(ack_object(flat())) + 12, value)
        run(f"invalid-symbol-name-{index}", data=bad,
            error="symbol name is outside the string table.")
    for label, field, value in (("symbol-offset-overflow", 12, 0xffffffff),
                                 ("string-end-overflow", 16, 0xffffffff)):
        # A short symbol table stops a predecessor before it can allocate a
        # declared multi-gigabyte string area; current offset checks run first.
        bad = bytearray(named[:-7])
        struct.pack_into("<I", bad, field, value)
        run(label, data=bad, error="ACK symbol table exceeds 32-bit file offsets.")

    unknown = requested - seen
    if unknown:
        raise ValueError("unknown case(s): " + ", ".join(sorted(unknown)))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS,
                        help="component ABI; defaults to the native host with --aelflod")
    parser.add_argument("--cc", help="C compiler for the component build")
    parser.add_argument("--aelflod", type=Path, help="test an existing converter without rebuilding it")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--case", action="append", default=[], help="run only this named case (repeatable)")
    parser.add_argument("--output", type=Path, default=Path(".obj/aelflod.json"))
    args = parser.parse_args()
    if args.aelflod and (args.cc or args.sanitize):
        parser.error("--aelflod is separate from --cc and --sanitize")
    if not args.aelflod and not args.cc:
        parser.error("provide --cc or --aelflod")
    if args.model is None:
        if not args.aelflod:
            parser.error("component builds require --model")
        sizes = (ctypes.sizeof(ctypes.c_long), ctypes.sizeof(ctypes.c_void_p))
        args.model = next((name for name in ("lp64", "llp64") if MODELS[name] == sizes), None)
        if args.model is None:
            parser.error("provide --model for this installed converter's host")
    wasm = args.model == "wasm32"
    sources = [Path(__file__).resolve(), ROOT / "util/amisc/aelflod.c", ROOT / "h/out.h"]
    before = {str(path.relative_to(ROOT)): sha256(path.read_bytes()) for path in sources}
    report = {"model": args.model, "runner": platform.platform(), "sanitized": args.sanitize,
              "source_sha256": before,
              "mode": "installed" if args.aelflod else "component"}
    with tempfile.TemporaryDirectory(prefix="ack-aelflod-") as tmp:
        work = Path(tmp).resolve()
        if args.aelflod:
            target = args.aelflod.resolve()
        else:
            report["compiler"] = subprocess.check_output(
                [args.cc, "--version"], text=True, timeout=30).splitlines()[0]
            model = work / "model.h"
            long_size, ptr_size = MODELS[args.model]
            model.write_text(f'_Static_assert(sizeof(long) == {long_size} && '
                             f'sizeof(void*) == {ptr_size}, "wrong host model");\n', encoding="ascii")
            flags = ["-std=c11", "-O2", "-Ih", "-include", str(model)]
            if args.sanitize:
                flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
            if wasm:
                flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
            target = work / ("aelflod.js" if wasm else "aelflod.exe")
            subprocess.run([args.cc, *flags, "util/amisc/aelflod.c", "-o", str(target)],
                           cwd=ROOT, check=True, timeout=180)
        binary_paths = [target, target.with_suffix(".wasm")] if wasm else [target]
        binaries = {path.name: sha256(path.read_bytes()) for path in binary_paths}
        report["converter_sha256"] = binaries
        report["checks"] = exercise(work, ["node", str(target)] if wasm else [str(target)],
                                    selected=args.case)
        if binaries != {path.name: sha256(path.read_bytes()) for path in binary_paths}:
            raise ValueError("converter changed during the regression")
    after = {str(path.relative_to(ROOT)): sha256(path.read_bytes()) for path in sources}
    if before != after:
        raise ValueError("source changed during the regression")
    report["source_unchanged"] = True
    report["converter_unchanged"] = True
    report["count"] = len(report["checks"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{args.model}: aelflod passed {report['count']} cases ({report['mode']})")


if __name__ == "__main__":
    main()
