#!/usr/bin/env python3
"""Check AVR HEX conversion against independent records and bounded ACK fixtures."""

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
UNCHANGED = b"existing flash image\x00\xff"
MAX_OUTPUT = 200000


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def ack_object(sections, *, names=0, prefix=b"", magic=0x202, stamp=0, flags=0):
    """Encode (base address, initialized bytes) and an optional valid symbol table."""
    offset = 20 + 20 * len(sections) + len(prefix)
    emitted = len(prefix) + sum(len(data) for _, data in sections)
    strings = b"".join(f"s{index:04x}\0".encode("ascii") for index in range(names))
    header = struct.pack("<6H2I", magic, stamp, flags, len(sections), 0,
                         names, emitted, len(strings))
    table, contents = [], [prefix]
    for base, data in sections:
        table.append(struct.pack("<5I", base, len(data), offset, len(data), 1))
        contents.append(data)
        offset += len(data)
    # Distinct external absolute symbols with unique terminated names and
    # values. Symbol count is independent of the number of sections.
    symbols = b"".join(struct.pack("<IHHI", offset + names * 12 + index * 6, 0x81, 0, index)
                       for index in range(names))
    result = header + b"".join(table + contents) + symbols + strings
    if len(result) > 2000000:
        raise ValueError("fixture exceeds the regression's size bound")
    return result


def hex_bytes(sections):
    """Build Intel HEX records directly from the selected flash bytes."""
    records = []
    for address, payload in sections:
        if address:
            continue
        for offset in range(0, len(payload), 16):
            data = payload[offset:offset + 16]
            record = bytes([len(data)]) + offset.to_bytes(2, "big") + b"\x00" + data
            record += bytes([-sum(record) & 255])
            assert sum(record) & 255 == 0
            records.append(b":" + record.hex().upper().encode() + b"\n")
    return b"".join(records) + b":00000001FF\n"


def warnings(sections):
    return "".join(f"aihexlod: warning: section not flash at 0x{base:x} is not flash; "
                   "left out of the HEX file\n" for base, data in sections if base and data)


def exercise(work, command, model, *, selected=(), stdout_error_device=None):
    checks = {}
    requested, seen = set(selected), set()

    def run(label, *, sections=None, data=None, expected=None, error=None,
            stream=False, options=()):
        seen.add(label)
        if requested and label not in requested:
            return
        if sections is None:
            sections = [(0, b"\x0c\x94\x00\x00")]
        if data is None:
            data = ack_object(sections)
        if expected is None and error is None:
            expected = hex_bytes(sections)
        source, destination = work / "input.out", work / "image.hex"
        source.write_bytes(data)
        destination.write_bytes(UNCHANGED)
        arguments = [*command, *options]
        if not stream:
            arguments += ["-o", "image.hex"]
        arguments += ["input.out"]
        result = subprocess.run(arguments, cwd=work, timeout=30, capture_output=True)
        if destination.exists() and destination.stat().st_size > MAX_OUTPUT:
            raise ValueError(f"{label}: converter exceeded the output size bound")
        retained = destination.read_bytes() if destination.exists() else None
        output = result.stdout if stream else retained
        # HEX is text. Windows CRLF is normalized; binary input hashes are exact.
        if output is not None:
            output = output.replace(b"\r\n", b"\n")
        stderr = result.stderr.decode("utf-8", errors="replace").replace("\r\n", "\n")
        receipt = {"input_sha256": sha256(data), "input_size": len(data),
                   "options": list(options), "returncode": result.returncode}
        if error is not None:
            if (result.returncode != 1 or stderr != "aihexlod: " + error + "\n"
                    or result.stdout or retained != UNCHANGED):
                raise ValueError(f"{label}: expected {error!r} and unchanged output; "
                                 f"exit={result.returncode}, stderr={stderr!r}, "
                                 f"output={None if output is None else output[:80]!r}")
            receipt.update(error=error, output_preserved=retained == UNCHANGED,
                           output_absent=retained is None)
        else:
            if (result.returncode or stderr != warnings(sections)
                    or (not stream and result.stdout) or output != expected):
                raise ValueError(f"{label}: exit={result.returncode}, stderr={stderr!r}, "
                                 f"output={None if output is None else output[:80]!r}; "
                                 f"expected={expected[:80]!r}")
            receipt.update(output_sha256=sha256(output), output_size=len(output),
                           warnings=stderr)
        checks[label] = receipt

    run("flash")
    run("flash-stdout", stream=True)
    run("no-sections", sections=[])
    run("empty-flash", sections=[(0, b"")])
    for count in (1, 2, 15, 16, 17, 31, 32, 33, 255, 256, 257, 32767, 32768):
        run(f"flash-length-{count}", sections=[(0, bytes((i * 29 + 7) & 255 for i in range(count)))])
    for count in (1, 65, 66, 128, 1024, 65535):
        run(f"symbols-{count}", data=ack_object([(0, b"\x0c\x94\x00\x00")], names=count))
    run("flash-offset-padding", data=ack_object([(0, b"\x0c\x94\x00\x00")], prefix=bytes(13)))
    run("maximum-sections", sections=[(0, b"OK")] + [(0x100, b"")] * 63)
    # Keep the existing ATmega328P convention: initialized nonzero sections
    # are warnings, including an independently located .rom-like section.
    for base in (1, 0x100, 0x7fff, 0x8000, 0x80000000, 0xffffffff):
        run(f"nonzero-{base:x}", sections=[(0, b"FLASH"), (base, b"RAM")])
    run("nonzero-first", sections=[(0x100, b"RAM"), (0, b"FLASH")])
    flash_and_ram = [(0, b"FLASH"), (0x100, b"RAM")]
    run("unread-ram", sections=flash_and_ram, data=ack_object(flash_and_ram)[:-3])
    run("only-nonzero", sections=[(0x100, b"RAM")])
    run("multiple-base-zero", sections=[(0, b"ONE"), (0, b"TWO")])
    run("bad-magic", data=ack_object([(0, b"A")], magic=0), error="this isn't an ack.out file")
    run("wide-stamp", data=ack_object([(0, b"A")], stamp=1), error="wide object not supported")
    run("wide-flag", data=ack_object([(0, b"A")], flags=0x10), error="wide object not supported")
    run("short-header", data=ack_object([(0, b"A")])[:19],
        error="cannot read the header (this isn't an ack.out file)")
    run("short-section-table", data=ack_object([(0, b"A")])[:39],
        error="cannot read the section table")
    run("too-many-sections", data=ack_object([(0, b"")] * 65), error="too many sections")
    run("oversized-flash", sections=[(0, bytes(32769))],
        error=".text at 0x0..0x8000 does not fit in 32768 bytes of flash")
    run("oversized-second-flash", sections=[(0, b"FIRST"), (0, bytes(32769))],
        error=".text at 0x0..0x8000 does not fit in 32768 bytes of flash")
    maximum = bytearray(ack_object([(0, b"A")]))
    struct.pack_into("<I", maximum, 32, 0xffffffff)
    run("maximum-flash-length", data=maximum,
        error=".text at 0x0..0xfffffffe does not fit in 32768 bytes of flash")
    offset = bytearray(ack_object([(0, b"A")]))
    struct.pack_into("<I", offset, 28, 0xffffffff)
    if MODELS[model][0] == 4:
        run("maximum-file-offset", data=offset,
            error="flash section offset does not fit host file positions")
    else:
        run("maximum-file-offset", data=offset, error="short read in input.out")
    run("short-flash", data=ack_object([(0, b"A")])[:-1],
        error="short read in input.out")
    run("short-after-record", data=ack_object([(0, b"A" * 17)])[:-1],
        error="short read in input.out")
    two_sections = ack_object([(0, b"FIRST"), (0, b"SECOND")])[:-1]
    run("short-second-flash", data=two_sections, error="short read in input.out")
    run("short-second-flash-stdout", data=two_sections, stream=True,
        error="short read in input.out")
    run("unknown-option", options=["-z"], error="unknown option -z")

    if stdout_error_device is not None:
        label = "buffered-stdout-error"
        seen.add(label)
        if not requested or label in requested:
            data = ack_object([(0, b"FLASH")])
            (work / "input.out").write_bytes(data)
            with stdout_error_device.open("wb") as sink:
                result = subprocess.run([*command, "input.out"], cwd=work,
                                        timeout=30, stdout=sink, stderr=subprocess.PIPE)
            if result.returncode != 1 or result.stderr != b"aihexlod: write error\n":
                raise ValueError(f"{label}: exit={result.returncode}, stderr={result.stderr!r}")
            checks[label] = {"input_sha256": sha256(data), "input_size": len(data),
                             "returncode": result.returncode, "error": "write error"}

    unknown = requested - seen
    if unknown:
        raise ValueError("unknown case(s): " + ", ".join(sorted(unknown)))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS,
                        help="component ABI; defaults to the native host with --aihexlod")
    parser.add_argument("--cc", help="C compiler for the component build")
    parser.add_argument("--aihexlod", type=Path, help="test an existing converter without rebuilding it")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--stdout-error-device", type=Path,
                        help="optional write-failing stdout device, such as /dev/full on Linux")
    parser.add_argument("--case", action="append", default=[], help="run only this named case (repeatable)")
    parser.add_argument("--output", type=Path, default=Path(".obj/aihexlod.json"))
    args = parser.parse_args()
    if args.aihexlod and (args.cc or args.sanitize):
        parser.error("--aihexlod is separate from --cc and --sanitize")
    if not args.aihexlod and not args.cc:
        parser.error("provide --cc or --aihexlod")
    if args.model is None:
        if not args.aihexlod:
            parser.error("component builds require --model")
        sizes = (ctypes.sizeof(ctypes.c_long), ctypes.sizeof(ctypes.c_void_p))
        args.model = next((name for name in ("lp64", "llp64") if MODELS[name] == sizes), None)
        if args.model is None:
            parser.error("provide --model for this installed converter's host")
    wasm = args.model == "wasm32"
    sources = [Path(__file__).resolve(), ROOT / "util/amisc/aihexlod.c", ROOT / "h/out.h"]
    before = {str(path.relative_to(ROOT)): sha256(path.read_bytes()) for path in sources}
    report = {"model": args.model, "runner": platform.platform(), "sanitized": args.sanitize,
              "source_sha256": before,
              "mode": "installed" if args.aihexlod else "component"}
    with tempfile.TemporaryDirectory(prefix="ack-aihexlod-") as tmp:
        work = Path(tmp).resolve()
        if args.aihexlod:
            target = args.aihexlod.resolve()
        else:
            report["compiler"] = subprocess.check_output(
                [args.cc, "--version"], text=True, timeout=30).splitlines()[0]
            model = work / "model.h"
            long_size, ptr_size = MODELS[args.model]
            model.write_text(f'_Static_assert(sizeof(long) == {long_size} && '
                             f'sizeof(void*) == {ptr_size}, "wrong host model");\n', encoding="ascii")
            flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-Ih", "-include", str(model)]
            if args.sanitize:
                flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
            if wasm:
                flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
            target = work / ("aihexlod.js" if wasm else "aihexlod.exe")
            subprocess.run([args.cc, *flags, "util/amisc/aihexlod.c", "-o", str(target)],
                           cwd=ROOT, check=True, timeout=180)
        binary_paths = [target, target.with_suffix(".wasm")] if wasm else [target]
        binaries = {path.name: sha256(path.read_bytes()) for path in binary_paths}
        report["converter_sha256"] = binaries
        report["checks"] = exercise(work, ["node", str(target)] if wasm else [str(target)],
                                    args.model, selected=args.case,
                                    stdout_error_device=args.stdout_error_device)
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
    print(f"{args.model}: aihexlod passed {report['count']} cases ({report['mode']})")


if __name__ == "__main__":
    main()
