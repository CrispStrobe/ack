#!/usr/bin/env python3
"""Check flat and i51 image conversion with independent bounded ACK fixtures."""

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
UNCHANGED = b"existing image\x00\xff"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def ack_object(sections, *, flags=0):
    """Encode (address, memory size, initial bytes, alignment) in disk format."""
    offset = 20 + 20 * len(sections)
    total = sum(len(data) for _, _, data, _ in sections)
    if total > 65537:
        raise ValueError("fixture payload exceeds the test's size bound")
    header = struct.pack("<6H2I", 0x202, 0, flags, len(sections), 0, 0, total, 0)
    table, contents = [], []
    for base, size, data, alignment in sections:
        table.append(struct.pack("<5I", base, size, offset, len(data), alignment))
        contents.append(data)
        offset += len(data)
    return header + b"".join(table + contents)


def ihex(payload):
    """Encode the documented 16-bit, zero-based HEX format from raw bytes."""
    if len(payload) > 65536:
        raise ValueError("the HEX oracle has a 16-bit address space")
    records = []
    for address in range(0, len(payload), 16):
        chunk = payload[address:address + 16]
        body = struct.pack(">BHB", len(chunk), address, 0) + chunk
        records.append(b":" + body.hex().upper().encode("ascii")
                       + b"%02X\n" % (-sum(body) & 255))
    return b"".join(records) + b":00000001FF\n"


def flat(payload=b"ACK", base=0x100, *, tail=0, bss=0, end=False):
    size = len(payload) + tail
    sections = [(base, size, payload, 1), (base + size, 0, b"", 1),
                (base + size, 0, b"", 1), (base + size, bss, b"", 1)]
    if end:
        sections.append((base + size + bss, 0, b"", 1))
    return ack_object(sections)


def i51():
    sections = [(0, 3, b"ABC", 1), (4, 3, b"de", 4),
                (0x100, 4, b"FG", 1), (0x104, 8, b"", 1),
                (0x10c, 0, b"", 1), (0x20, 3, b"Hi", 1),
                (0x23, 5, b"", 1)]
    return ack_object(sections), b"ABC\0de\0FG\0\0Hi\0"


def exercise(work, command, *, selected=()):
    checks = {}
    requested = set(selected)
    seen = set()

    def run(label, options=(), *, data=None, expected=None, error=None,
            preserve=True, prefix=None, stream=False):
        seen.add(label)
        if requested and label not in requested:
            return
        if data is None:
            data = flat()
        if expected is not None and len(expected) > 200000:
            raise ValueError(f"{label}: expected output exceeds the test bound")
        source = work / "input.out"
        dest = work / "image"
        source.write_bytes(data)
        dest.write_bytes(UNCHANGED)
        if prefix is not None:
            (work / "prefix.bin").write_bytes(prefix)
        arguments = [*command, *options]
        if not stream:
            arguments += ["input.out", "image"]
        result = subprocess.run(arguments, cwd=work, input=data if stream else None,
                                timeout=30, capture_output=True)
        output = result.stdout if stream else dest.read_bytes() if dest.exists() else None
        stderr = result.stderr.decode("utf-8", errors="replace")
        receipt = {"input_sha256": sha256(data), "options": list(options),
                   "returncode": result.returncode}
        if error is not None:
            lines = stderr.splitlines()
            if (result.returncode != 1 or len(lines) != 1
                    or not lines[0].endswith(": " + error)
                    or result.stdout or (preserve and output != UNCHANGED)
                    or (not preserve and output is not None)):
                raise ValueError(f"{label}: expected {error!r}, preserved={preserve}; "
                                 f"exit={result.returncode}, stderr={stderr!r}, "
                                 f"output={None if output is None else output[:64]!r}")
            receipt.update(error=error, output_preserved=output == UNCHANGED,
                           output_absent=output is None)
        else:
            if "-x" in options:
                output = output.replace(b"\r\n", b"\n") if output is not None else None
                for line in (output or b"").splitlines():
                    record = bytes.fromhex(line[1:].decode("ascii"))
                    if (not line.startswith(b":") or len(record) != record[0] + 5
                            or sum(record) & 255):
                        raise ValueError(f"{label}: invalid HEX record {line!r}")
            if (result.returncode or stderr or (not stream and result.stdout)
                    or output != expected):
                raise ValueError(f"{label}: exit={result.returncode}, stderr={stderr!r}, "
                                 f"output={None if output is None else output[:64]!r}; "
                                 f"expected={expected[:64]!r}")
            receipt.update(output_sha256=sha256(output), output_size=len(output))
        checks[label] = receipt

    run("flat-four-sections", expected=b"ACK")
    run("flat-five-sections", data=flat(end=True), expected=b"ACK")
    run("flat-zero-tail", data=flat(tail=7, bss=19), expected=b"ACK" + bytes(7))
    run("flat-hex", ("-x",), expected=ihex(b"ACK"))
    run("flat-stdin", expected=b"ACK", stream=True)
    run("flat-stdin-hex", ("-x",), expected=ihex(b"ACK"), stream=True)
    run("empty-binary", data=flat(b""), expected=b"")
    run("empty-hex", ("-x",), data=flat(b""), expected=ihex(b""))
    for base in (0x7ffffff0, 0x80000000, 0xfffffff0):
        run(f"high-base-{base:x}", data=flat(b"ABCD", base), expected=b"ABCD")
    # Non-power-of-two alignment is allowed by the loader's documented layout.
    aligned = ack_object([(0x101, 2, b"AB", 1), (0x104, 3, b"C", 4),
                          (0x108, 2, b"D", 3), (0x10a, 4, b"", 1)])
    aligned_bytes = b"AB\0C\0\0\0D\0"
    run("flat-alignment", data=aligned, expected=aligned_bytes)
    run("flat-alignment-hex", ("-x",), data=aligned, expected=ihex(aligned_bytes))
    run("flat-alignment-limit", ("-l", "8"), data=aligned,
        error="image is 9 bytes; the limit is 8.")

    rom = ack_object([(0x8000, 3, b"ABC", 1), (0x8003, 2, b"de", 1),
                      (0x100, 3, b"FG", 1), (0x103, 5, b"", 1),
                      (0x108, 0, b"", 1)])
    rom_bytes = b"ABCdeFG\0"
    run("rom-data-copy", ("-r",), data=rom, expected=rom_bytes)
    run("rom-data-copy-hex", ("-r", "-x"), data=rom, expected=ihex(rom_bytes))
    run("rom-exact-limit", ("-r", "-l", "8", "-m", "0x108"), data=rom,
        expected=rom_bytes)
    run("rom-over-limit", ("-r", "-l", "7"), data=rom,
        error="image is 8 bytes; the limit is 7.")
    run("ram-over-limit", ("-r", "-m", "0x107"), data=rom,
        error="data and bss end at 0x108; the limit is 0x107 (RAM below the stack).")
    image51, bytes51 = i51()
    run("i51-data-copy", ("-r",), data=image51, expected=bytes51)
    run("i51-data-copy-hex", ("-r", "-x"), data=image51, expected=ihex(bytes51))
    run("i51-exact-limits", ("-r", "-l", "14", "-m", "0x10c", "-i", "0x28"),
        data=image51, expected=bytes51)
    run("i51-rom-over-limit", ("-r", "-l", "13"), data=image51,
        error="image is 14 bytes; the limit is 13.")
    run("i51-idata-over-limit", ("-r", "-i", "0x27"), data=image51,
        error="idata variables end at 0x28; the limit is 0x27 (RAM below the hardware stack).")

    # Zero keeps its historical meaning; every other limit is unsigned 32-bit.
    for option in ("-l", "-m", "-i"):
        for label, value in (("zero", "0"), ("decimal", "1024"), ("octal", "02000"),
                             ("hex", "0x400"), ("positive", "+1024"),
                             ("positive-hex", "+0X400"), ("space-hex", " \t+0x400"),
                             ("maximum", "4294967295"), ("maximum-hex", "0xffffffff")):
            run(f"{option[1]}-{label}", ("-r", option, value), data=image51, expected=bytes51)
        for index, value in enumerate(("4294967296", "0x100000000", "0x100000400",
                                       "18446744073709551616", "-1", " -1", "-0x1",
                                       "-18446744073709551615", "1024junk", "1024 ",
                                       "", "nonsense", "08", "0x", "0X", "+0x", "+0X",
                                       " 0x", " \t+0X", "+", " ")):
            run(f"{option[1]}-bad-number-{index}", (option, value), error=f"bad number '{value}'")

    prefix = b"P\x00\xff\r\n"
    run("prefix-binary", ("-p", "prefix.bin"), prefix=prefix, expected=prefix + b"ACK")
    run("prefix-hex", ("-p", "prefix.bin", "-x"), prefix=prefix,
        expected=ihex(prefix + b"ACK"))
    run("missing-prefix", ("-p", "missing.bin"), error="unable to open prefix file.")
    payload = bytes(range(256)) * 256
    run("hex-full-window", ("-x",), data=flat(payload, 0), expected=ihex(payload))
    run("hex-too-large", ("-x",), data=flat(payload + b"X", 0),
        error="image is larger than 64 KB; Intel HEX here is 16-bit.")
    run("hex-prefix-over-limit", ("-p", "prefix.bin", "-x"), data=flat(payload, 0),
        prefix=b"X", error="image is larger than 64 KB; Intel HEX here is 16-bit.")
    run("hex-prefix-alone-over-limit", ("-p", "prefix.bin", "-x"), data=flat(b"", 0),
        prefix=bytes(65537), error="image is larger than 64 KB; Intel HEX here is 16-bit.")

    last = ack_object([(0xfffffffc, 2, b"AB", 1), (0xfffffffe, 0, b"", 1),
                       (0xfffffffe, 0, b"", 1), (0xfffffffe, 2, b"", 1)])
    run("last-address", data=last, expected=b"AB")
    run("last-address-ram-limit", ("-m", "0xffffffff"), data=last,
        error="data and bss end at 0x100000000; the limit is 0xffffffff (RAM below the stack).")
    last_idata = ack_object([(0, 3, b"ABC", 1), (4, 3, b"de", 4),
                            (0x100, 4, b"FG", 1), (0x104, 8, b"", 1),
                            (0x10c, 0, b"", 1), (0xfffffff0, 0, b"", 1),
                            (0xfffffff0, 16, b"", 1)])
    run("idata-last-address", ("-r",), data=last_idata, expected=b"ABC\0de\0FG\0\0")
    run("idata-last-address-limit", ("-r", "-i", "0xffffffff"), data=last_idata,
        error="idata variables end at 0x100000000; the limit is 0xffffffff (RAM below the hardware stack).")
    for index in range(7):
        bad = bytearray(image51)
        struct.pack_into("<I", bad, 20 + index * 20 + 16, 0)
        run(f"zero-alignment-{index}", ("-r",), data=bad,
            error=f"section {index} has zero alignment.")
    # BSS already stops the predecessor before output, keeping this fixture bounded.
    bad = bytearray(flat())
    struct.pack_into("<I", bad, 20 + 3 * 20 + 12, 1)
    run("file-data-exceeds-size", data=bad,
        error="section 3 has more file data than its size.")
    # Padding makes the predecessor's output four bytes, even though its TEXT
    # section wrongly accepts two initial bytes in one byte of declared memory.
    bad = ack_object([(0, 1, b"AB", 1), (4, 0, b"", 4),
                      (4, 0, b"", 1), (4, 0, b"", 1)])
    run("text-file-data-exceeds-size", data=bad,
        error="section 0 has more file data than its size.")
    bad = bytearray(flat())
    struct.pack_into("<II", bad, 20 + 3 * 20, 0xffffffff, 2)
    run("section-end-overflow", data=bad, error="section 3 exceeds 32-bit addresses.")
    bad = bytearray(image51)
    struct.pack_into("<II", bad, 20 + 6 * 20, 0xffffffff, 2)
    run("idata-end-overflow", ("-r",), data=bad, error="section 6 exceeds 32-bit addresses.")
    run("short-header", data=flat()[:19], error="failed to read file header.")
    run("short-section-table", data=flat()[:85], error="failed to read section header 3.")
    run("short-section-data", data=flat()[:-1], error="failed to read section data.",
        preserve=False)

    unknown = requested - seen
    if unknown:
        raise ValueError("unknown case(s): " + ", ".join(sorted(unknown)))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS,
                        help="component ABI; defaults to the native host with --aslod")
    parser.add_argument("--cc", help="C compiler for the component build")
    parser.add_argument("--aslod", type=Path, help="test an existing converter without rebuilding it")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--case", action="append", default=[], help="run only this named case (repeatable)")
    parser.add_argument("--output", type=Path, default=Path(".obj/aslod.json"))
    args = parser.parse_args()
    if args.aslod and (args.cc or args.sanitize):
        parser.error("--aslod is separate from --cc and --sanitize")
    if not args.aslod and not args.cc:
        parser.error("provide --cc or --aslod")
    if args.model is None:
        if not args.aslod:
            parser.error("component builds require --model")
        sizes = (ctypes.sizeof(ctypes.c_long), ctypes.sizeof(ctypes.c_void_p))
        args.model = next((name for name in ("lp64", "llp64") if MODELS[name] == sizes), None)
        if args.model is None:
            parser.error("provide --model for this installed converter's host")
    wasm = args.model == "wasm32"
    sources = [Path(__file__).resolve(), ROOT / "util/amisc/aslod.c", ROOT / "h/out.h"]
    before = {str(path.relative_to(ROOT)): sha256(path.read_bytes()) for path in sources}
    report = {"model": args.model, "runner": platform.platform(), "sanitized": args.sanitize,
              "source_sha256": before,
              "mode": "installed" if args.aslod else "component"}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        if args.aslod:
            target = args.aslod.resolve()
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
            target = work / ("aslod.js" if wasm else "aslod.exe")
            subprocess.run([args.cc, *flags, "util/amisc/aslod.c", "-o", str(target)],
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
    print(f"{args.model}: aslod passed {report['count']} cases ({report['mode']})")


if __name__ == "__main__":
    main()
