#!/usr/bin/env python3
"""Check PE32 conversion with independent bytes and bounded ACK fixtures."""

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
MODELS = {"lp64": (8, 8), "llp64": (4, 8), "wasm32": (4, 4)}
UNCHANGED = b"existing executable\x00\xff"
MAX_OUTPUT = 200000
IMAGE_BASE = 0x400000
SECTION_ALIGNMENT = 4096
FILE_ALIGNMENT = 512
NO_IMPORTS = "Warning: no __imp_ symbols: the image imports nothing.\n"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def round_up(value, boundary):
    return ((value + boundary - 1) // boundary) * boundary


def segments(*, base=0x401000, text=b"\x31\xc0\xc3", rom=b"ROM", data=b"DATA",
             bss=17, end=False):
    """Describe ordinary independently initialized TEXT/ROM/DATA and BSS."""
    result = [(base, len(text), text, 4096),
              (base + 4096, len(rom), rom, 4096),
              (base + 8192, len(data), data, 4096),
              (base + 12288, bss, b"", 4096)]
    if end:
        result.append((base + 12288 + round_up(bss, 4096), 0, b"", 4096))
    return result


def minimal():
    return [(0x401000, 3, b"\x31\xc0\xc3", 4096),
            (0x402000, 0, b"", 4096), (0x402000, 0, b"", 4096),
            (0x402000, 0, b"", 4096)]


def ack_object(sections, symbols=(), *, order=None, padding=b"",
               magic=0x202, stamp=0, flags=0):
    """Encode the disk format, allowing payload order to differ from section order.

    Symbols are (name bytes or None, section type, absolute value). A name's
    terminator is explicit so malformed string tables need no huge allocation.
    """
    if order is None:
        order = list(range(len(sections)))
    if sorted(order) != list(range(len(sections))):
        raise ValueError("payload order must be a section permutation")
    offset = 20 + 20 * len(sections)
    offsets = {}
    payload = bytearray(padding)
    for index in order:
        offsets[index] = offset + len(payload)
        payload.extend(sections[index][2])
    if len(payload) > 65536:
        raise ValueError("fixture payload exceeds the test's size bound")
    strings = bytearray()
    names = bytearray()
    string_offset = offset + len(payload) + 12 * len(symbols)
    for name, kind, value in symbols:
        names.extend(struct.pack("<IHHI", string_offset + len(strings) if name is not None else 0,
                                 kind, 0, value))
        if name is not None:
            strings.extend(name)
    header = struct.pack("<6H2I", magic, stamp, flags, len(sections), 0,
                         len(symbols), len(payload), len(strings))
    table = b"".join(struct.pack("<5I", base, size, offsets[index], len(data), alignment)
                     for index, (base, size, data, alignment) in enumerate(sections))
    result = header + table + payload + names + strings
    if len(result) > MAX_OUTPUT:
        raise ValueError("fixture exceeds the regression's size bound")
    return bytes(result)


def with_field(data, offset, value, fmt="<I"):
    result = bytearray(data)
    struct.pack_into(fmt, result, offset, value)
    return bytes(result)


def import_symbols(imports):
    return [(b"__imp_" + name.encode("ascii") + b"\0", 0x82 + section, address)
            for name, section, address in imports]


def pe_bytes(sections, imports=()):
    """Encode the expected PE32 contract using Python integers and fixed fields.

    Inputs describe addresses and initialized bytes, independently of physical
    ACK offsets. The oracle names every PE header field and constructs the
    loader's import structures separately from the converter.
    """
    imports = sorted(imports, key=lambda item: item[2])
    count = len(imports)
    idata_rva = sections[3][0] - IMAGE_BASE + round_up(sections[3][1], 4096)
    lookup_rva = idata_rva + 40
    hint_rva = lookup_rva + 4 * (count + 1)
    hint_names, hint_addresses = bytearray(), []
    for name, _, _ in imports:
        hint_addresses.append(hint_rva + len(hint_names))
        entry = b"\0\0" + name.encode("ascii") + b"\0"
        hint_names.extend(entry + bytes(len(entry) % 2))
    dll_rva = hint_rva + len(hint_names)
    iat_rva = imports[0][2] - IMAGE_BASE if imports else 0
    thunks = b"".join(struct.pack("<I", address) for address in hint_addresses) + bytes(4)
    idata = (struct.pack("<5I", lookup_rva, 0, 0, dll_rva, iat_rva)
             + bytes(20) + thunks + hint_names + b"kernel32.dll\0")
    idata += bytes(len(idata) % 2)
    specs = []
    characteristics = (0x60000020, 0xc0000040, 0xc0000040, 0xc0000080)
    for index, name in enumerate((".text", ".rdata", ".data", ".bss")):
        size = (sections[index + 1][0] - sections[index][0]
                if index < 3 else round_up(sections[3][1], 4096))
        specs.append({"name": name, "rva": sections[index][0] - IMAGE_BASE,
                      "size": size, "bytes": sections[index][2] if index < 3 else b"",
                      "raw": round_up(size, 512) if index < 3 else 0,
                      "flags": characteristics[index]})
    specs.append({"name": ".idata", "rva": idata_rva, "size": len(idata),
                  "bytes": idata, "raw": round_up(len(idata), 512), "flags": 0x40000040})
    populated = [section for section in specs if section["size"]]
    header_size = round_up(128 + 4 + 20 + 224 + 40 * len(populated), 512)
    next_offset = header_size
    for section in specs:
        section["offset"] = next_offset
        next_offset += section["raw"]
    image_size = round_up(idata_rva + len(idata), 4096)
    if not 0 <= IMAGE_BASE + image_size <= 1 << 32 or next_offset > MAX_OUTPUT:
        raise ValueError("oracle exceeds the bounded PE32 image")
    output = bytearray(next_offset)
    struct.pack_into("<14H", output, 0, 0x5a4d, 0x90, 3, 0, 4, 0, 0xffff,
                     0, 0xb8, 0, 0, 0, 0x40, 0)
    struct.pack_into("<I", output, 0x3c, 0x80)
    stub = (bytes.fromhex("0e1fba0e00b409cd21b8014ccd21")
            + b"This program cannot be run in DOS mode.\r\r\n$")
    output[0x40:0x40 + len(stub)] = stub
    output[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", output, 0x84, 0x14c, len(populated),
                     0, 0, 0, 224, 0x10f)
    optional = 0x98
    struct.pack_into("<HBB", output, optional, 0x10b, 0, 0)
    struct.pack_into("<9I", output, optional + 4,
                     specs[0]["raw"], specs[1]["raw"] + specs[2]["raw"] + specs[4]["raw"],
                     specs[3]["size"], specs[0]["rva"], specs[0]["rva"], specs[1]["rva"],
                     IMAGE_BASE, 4096, 512)
    struct.pack_into("<6H", output, optional + 40, 4, 0, 0, 0, 4, 0)
    struct.pack_into("<4I", output, optional + 52, 0, image_size, header_size, 0)
    struct.pack_into("<HH6I", output, optional + 68, 3, 0, 0x100000, 0x100000,
                     0x100000, 0x1000, 0, 16)
    struct.pack_into("<II", output, optional + 96 + 8, idata_rva, 40)
    if count:
        struct.pack_into("<II", output, optional + 96 + 8 * 12,
                         iat_rva, 4 * (count + 1))
    for index, section in enumerate(populated):
        struct.pack_into("<8s6I2HI", output, optional + 224 + 40 * index,
                         section["name"].encode("ascii"), section["size"], section["rva"],
                         section["raw"], section["offset"] if section["raw"] else 0,
                         0, 0, 0, 0, section["flags"])
    for section in specs:
        data = section["bytes"]
        start = section["offset"]
        output[start:start + len(data)] = data
    if count:
        section_index = imports[0][1]
        start = specs[section_index]["offset"] + imports[0][2] - sections[section_index][0]
        if start + len(thunks) > specs[section_index]["offset"] + specs[section_index]["raw"]:
            raise ValueError("oracle imports escape their section")
        output[start:start + len(thunks)] = thunks
    return bytes(output)


def execute(arguments, work, destination, *, stdin_path=None, stdout_device=None):
    """Bound even a regressed writer that starts producing a huge sparse file."""
    stdout_path, stderr_path = work / "stdout.bin", work / "stderr.txt"
    with (stdout_device or stdout_path).open("wb") as stdout, stderr_path.open("wb") as stderr:
        stdin = stdin_path.open("rb") if stdin_path else subprocess.DEVNULL
        try:
            process = subprocess.Popen(arguments, cwd=work, stdin=stdin,
                                       stdout=stdout, stderr=stderr)
            deadline = time.monotonic() + 30
            while process.poll() is None:
                oversized = any(path.exists() and path.stat().st_size > MAX_OUTPUT
                                for path in (destination, stdout_path, stderr_path))
                if oversized or time.monotonic() >= deadline:
                    process.kill()
                    process.wait()
                    raise ValueError("converter exceeded the output or time bound")
                time.sleep(0.01)
            status = process.returncode
        finally:
            if stdin_path:
                stdin.close()
    if any(path.exists() and path.stat().st_size > MAX_OUTPUT
           for path in (destination, stdout_path, stderr_path)):
        raise ValueError("converter exceeded the output size bound")
    return status, b"" if stdout_device else stdout_path.read_bytes(), stderr_path.read_text(encoding="utf-8", errors="replace")


def exercise(work, command, checks, *, selected=(), stdout_error_device=None):
    requested, seen = set(selected), set()

    def run(label, *, sections=None, imports=(), symbols=None, data=None, expected=None,
            error=False, missing=False, stream=False, stdin=False, pipes=False, options=()):
        seen.add(label)
        if requested and label not in requested:
            return
        if sections is None:
            sections = minimal()
        if symbols is None:
            symbols = import_symbols(imports)
        if data is None:
            data = ack_object(sections, symbols)
        if not error and expected is None:
            expected = pe_bytes(sections, imports)
        source, destination = work / "input.out", work / "image.exe"
        source.write_bytes(data)
        destination.write_bytes(UNCHANGED)
        arguments = [*command, *options]
        if not stdin:
            arguments.append("missing.out" if missing else "input.out")
        if not stream:
            arguments.append("image.exe")
        if pipes:
            # This fixed, tiny valid image also checks standard streams whose
            # descriptors cannot seek. Its source/layout contain no large span.
            if not (stream and stdin) or len(data) > 1024:
                raise ValueError("pipe control requires a bounded stdio fixture")
            result = subprocess.run(arguments, cwd=work, input=data,
                                    capture_output=True, timeout=30)
            status, stdout = result.returncode, result.stdout
            stderr = result.stderr.decode("utf-8", errors="replace")
            if max(len(stdout), len(result.stderr)) > MAX_OUTPUT:
                raise ValueError("pipe control exceeded the output size bound")
        else:
            status, stdout, stderr = execute(arguments, work, destination,
                                             stdin_path=source if stdin else None)
        stderr = stderr.replace("\r\n", "\n")
        diagnostic = "\n".join(line if line.startswith("Warning: ") else line.split(": ", 1)[-1]
                               for line in stderr.splitlines())
        output = stdout if stream else destination.read_bytes() if destination.exists() else None
        receipt = {"input_sha256": sha256(data), "input_size": len(data),
                   "returncode": status, "diagnostic": diagnostic,
                   "output_preserved": output == UNCHANGED}
        if output is not None:
            receipt.update(output_sha256=sha256(output), output_size=len(output))
        checks[label] = receipt
        if error:
            if (status != 1 or not stderr or stdout or output != UNCHANGED
                    or "runtime error:" in stderr or "AddressSanitizer" in stderr):
                raise ValueError(f"{label}: expected a diagnosed refusal preserving the output; "
                                 f"exit={status}, stderr={stderr!r}, "
                                 f"output={None if output is None else output[:80]!r}")
        else:
            warning = "" if imports else NO_IMPORTS
            if (status or stderr != warning or (not stream and stdout) or output != expected):
                first = next((index for index, pair in enumerate(zip(output or b"", expected))
                              if pair[0] != pair[1]), None)
                raise ValueError(f"{label}: exit={status}, stderr={stderr!r}, first mismatch={first}, "
                                 f"output size={None if output is None else len(output)}, "
                                 f"expected size={len(expected)}")
            receipt["expected_sha256"] = sha256(expected)

    run("minimal")
    run("stdout-file", stream=True)
    run("stdin-stdout-files", stream=True, stdin=True)
    run("stdin-stdout-pipes", stream=True, stdin=True, pipes=True)
    run("all-sections", sections=segments())
    run("end-section", sections=segments(end=True))
    run("bss-rounding", sections=segments(bss=4097))
    run("high-address-valid", sections=segments(base=0xffffa000, bss=4096))
    for length in (1, 511, 512, 513, 4096):
        run(f"text-length-{length}", sections=segments(text=bytes((index * 29 + 7) & 255
                                                               for index in range(length))))
    ordinary = segments()
    run("offset-padding", sections=ordinary,
        data=ack_object(ordinary, padding=b"unused prefix bytes"))
    run("offset-reordered", sections=ordinary,
        data=ack_object(ordinary, order=[2, 0, 3, 1]))
    for section_index in (0, 1):
        sections = segments(text=bytes(16), rom=bytes(16))
        imports = [("WriteFile", section_index, sections[section_index][0] + 4),
                   ("GetStdHandle", section_index, sections[section_index][0])]
        run(f"imports-section-{section_index}", sections=sections, imports=imports)
    imported = segments(rom=bytes(12))
    imports = [("ExitProcess", 1, imported[1][0])]
    run("single-import", sections=imported, imports=imports)
    for label, base, error in (
            ("import-name-rva-below-ordinal-bit", 0x803fb000, False),
            ("import-name-rva-sets-ordinal-bit", 0x803fc000, True)):
        sections = segments(base=base, rom=bytes(8), bss=4096)
        slots = [("ExitProcess", 1, sections[1][0])]
        run(label, sections=sections, imports=slots, error=error)
    run("import-offset-padding", sections=imported, imports=imports,
        data=ack_object(imported, import_symbols(imports), padding=b"ignored prefix"))
    run("import-offset-reordered", sections=imported, imports=imports,
        data=ack_object(imported, import_symbols(imports), order=[2, 1, 0, 3]))
    for initialized in (4, 5, 6, 7):
        sections = list(imported)
        sections[1] = (sections[1][0], 8, bytes(initialized), 4096)
        run(f"zero-filled-terminator-{initialized}", sections=sections, imports=imports)
    run("unrelated-symbol", data=ack_object(minimal(), [(b"entry\0", 0x82, 0x401000)]))

    base = ack_object(minimal())
    for label, offset, value, fmt in (
            ("bad-magic", 0, 0, "<H"), ("wide-stamp", 2, 1, "<H"),
            ("wide-flag", 4, 0x10, "<H"), ("relocations", 8, 1, "<H"),
            ("section-count-zero", 6, 0, "<H"), ("section-count-three", 6, 3, "<H"),
            ("section-count-six", 6, 6, "<H"),
            ("text-below-image", 20, 0x3ff000, "<I"),
            ("text-overlaps-headers", 20, 0x400000, "<I"),
            ("text-unaligned", 20, 0x401001, "<I"),
            ("text-overlap", 24, 4097, "<I"),
            ("data-size-wrap", 64, 0xffffffff, "<I"),
            ("bss-size-wrap", 84, 0xffffffff, "<I"),
            ("text-file-exceeds-memory", 24, 1, "<I"),
            ("section-offset-outside-file", 28, 0xffffffff, "<I"),
            ("section-length-outside-file", 32, 0xffffffff, "<I"),
            ("text-alignment-three", 36, 3, "<I"),
            ("text-alignment-zero", 36, 0, "<I"),
            ("declared-emission-outside-file", 12, 0xffffffff, "<I")):
        run(label, data=with_field(base, offset, value, fmt), error=True)
    run("short-header", data=base[:19], error=True)
    run("short-section-table", data=base[:99], error=True)
    run("short-text", data=base[:-1], error=True)
    run("missing-input", missing=True, error=True)
    run("unknown-option", options=["-z"], error=True)

    for label, sections in (
            ("bss-initialized", segments()),
            ("section-order-reversed", segments()),
            ("end-nonempty", segments(end=True)),
            ("bss-address-overflow", segments(base=0xffffa000, bss=0x4000)),
            ("idata-address-overflow", segments(base=0xffffa000, bss=0x3000))):
        sections = list(sections)
        if label == "bss-initialized":
            address, size, _, alignment = sections[3]
            sections[3] = (address, size, b"x", alignment)
        elif label == "section-order-reversed":
            address, size, data, alignment = sections[1]
            sections[1] = (sections[0][0] - 4096, size, data, alignment)
        elif label == "end-nonempty":
            address, _, data, alignment = sections[4]
            sections[4] = (address, 1, data, alignment)
        run(label, sections=sections, error=True)

    run("unterminated-import-name", sections=imported,
        symbols=[(b"__imp_ExitProcess", 0x83, imported[1][0])], error=True)
    run("unterminated-unrelated-name",
        symbols=[(b"entry", 0x82, 0x401000)], error=True)
    named = ack_object(imported, import_symbols(imports))
    name_offset = 20 + 20 * len(imported) + sum(len(section[2]) for section in imported)
    string_offset = name_offset + 12
    run("symbol-before-strings", data=with_field(named, name_offset, string_offset - 1), error=True)
    run("symbol-after-strings", data=with_field(named, name_offset, len(named)), error=True)
    run("symbol-without-string-area", data=with_field(named, 16, 0), error=True)
    run("short-symbol-table", data=named[:name_offset + 11], error=True)
    run("short-string-area", data=named[:-1], error=True)
    for label, bad_imports in (
            ("import-unaligned", [("ExitProcess", 1, imported[1][0] + 1)]),
            ("import-before-section", [("ExitProcess", 1, imported[1][0] - 4)]),
            ("import-in-data", [("ExitProcess", 2, imported[2][0])]),
            ("imports-mixed-sections", [("ExitProcess", 0, imported[0][0]),
                                        ("WriteFile", 1, imported[1][0])]),
            ("imports-not-adjacent", [("ExitProcess", 1, imported[1][0]),
                                     ("WriteFile", 1, imported[1][0] + 8)]),
            ("imports-same-slot", [("ExitProcess", 1, imported[1][0]),
                                  ("WriteFile", 1, imported[1][0])])):
        run(label, sections=imported, imports=bad_imports, error=True)
    for label, size, data in (
            ("import-terminator-nonzero", 8, bytes(4) + b"x\0\0\0"),
            ("import-terminator-no-space", 4, bytes(4))):
        sections = list(imported)
        sections[1] = (sections[1][0], size, data, 4096)
        run(label, sections=sections, imports=imports, error=True)

    for hardlink in (False, True):
        label = "hardlinked-input-output" if hardlink else "same-input-output"
        seen.add(label)
        if requested and label not in requested:
            continue
        data = ack_object(minimal())
        source = work / "input.out"
        source.write_bytes(data)
        destination = work / "alias.exe" if hardlink else source
        if hardlink:
            destination.unlink(missing_ok=True)
            os.link(source, destination)
        status, stdout, stderr = execute([*command, source.name, destination.name], work, destination)
        original = source.read_bytes() if source.exists() else None
        output = destination.read_bytes() if destination.exists() else None
        checks[label] = {"input_sha256": sha256(data), "input_size": len(data),
                         "returncode": status, "input_preserved": original == data,
                         "output_preserved": output == data,
                         "diagnostic": "\n".join(line.split(": ", 1)[-1]
                                                for line in stderr.splitlines())}
        if status != 1 or not stderr or stdout or original != data or output != data:
            raise ValueError(f"{label}: expected a diagnosed refusal preserving both aliases; "
                             f"exit={status}, stderr={stderr!r}")
        if hardlink:
            destination.unlink()

    if stdout_error_device is not None:
        label = "buffered-stdout-error"
        seen.add(label)
        if not requested or label in requested:
            data = ack_object(minimal())
            source, destination = work / "input.out", work / "image.exe"
            source.write_bytes(data)
            destination.write_bytes(UNCHANGED)
            status, stdout, stderr = execute([*command, "input.out"], work, destination,
                                             stdout_device=stdout_error_device)
            checks[label] = {"input_sha256": sha256(data), "input_size": len(data),
                             "returncode": status, "output_preserved": destination.read_bytes() == UNCHANGED,
                             "write_error": "output write error" in stderr}
            if status != 1 or stdout or "output write error" not in stderr:
                raise ValueError(f"{label}: exit={status}, stderr={stderr!r}")
            if destination.read_bytes() != UNCHANGED:
                raise ValueError(f"{label}: unrelated destination changed")

    unknown = requested - seen
    if unknown:
        raise ValueError("unknown case(s): " + ", ".join(sorted(unknown)))


def predecessor_checks(work, command, checks):
    """Observe exact old results, rather than treating an arbitrary failure as evidence."""
    def run(label, data, expected, *, status=0, warning=NO_IMPORTS, diagnostic=None):
        source, destination = work / "input.out", work / "image.exe"
        source.write_bytes(data)
        destination.write_bytes(UNCHANGED)
        result, stdout, stderr = execute([*command, "input.out", "image.exe"], work, destination)
        stderr = stderr.replace("\r\n", "\n")
        output = destination.read_bytes() if destination.exists() else None
        checks[label] = {"input_sha256": sha256(data), "input_size": len(data),
                         "returncode": result, "output_absent": output is None,
                         "output_preserved": output == UNCHANGED}
        if output is not None:
            checks[label].update(output_sha256=sha256(output), output_size=len(output))
        if diagnostic:
            checks[label]["diagnostic"] = stderr.split(": ", 1)[-1].strip()
            matches_stderr = stderr.endswith(": " + diagnostic + "\n")
        else:
            matches_stderr = stderr == warning
        if result != status or stdout or not matches_stderr or output != expected:
            raise ValueError(f"predecessor {label}: expected exact legacy observation; "
                             f"exit={result}, stderr={stderr!r}, "
                             f"output={None if output is None else output[:80]!r}")
        checks[label]["expected_observation"] = True

    basic = minimal()
    run("minimal-unchanged", ack_object(basic), pe_bytes(basic))
    ordinary = segments()
    run("all-sections-unchanged", ack_object(ordinary), pe_bytes(ordinary))
    imported = segments(rom=bytes(12))
    imports = [("ExitProcess", 1, imported[1][0])]
    run("import-image-unchanged", ack_object(imported, import_symbols(imports)),
        pe_bytes(imported, imports), warning="")

    run("short-header-destroys-destination", ack_object(basic)[:19], None,
        status=1, diagnostic="failed to read file header.")
    # The predecessor reads initialized payloads sequentially from the end
    # of the section table, ignoring each declared os_foff. Derive the exact
    # wrong bytes it copies from the padded on-disk input.
    padded = ack_object(ordinary, padding=b"unused prefix bytes")
    cursor = 20 + 20 * len(ordinary)
    wrong = []
    for address, size, data, alignment in ordinary:
        wrong.append((address, size, padded[cursor:cursor + len(data)], alignment))
        cursor += len(data)
    broken_output = pe_bytes(wrong)
    if broken_output == pe_bytes(ordinary):
        raise ValueError("predecessor offset control must distinguish the expected image")
    run("offset-padding-copies-wrong-bytes", padded, broken_output)
    # uint32 alignment wrapped a 0xffffffff-byte BSS extent to zero. The
    # predecessor accepts the malformed image and emits the minimal image
    # byte-for-byte, with no BSS section and .idata back at RVA 0x2000.
    wrapped = with_field(ack_object(basic), 84, 0xffffffff)
    run("bss-wrap-accepted-as-empty", wrapped, pe_bytes(basic))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS,
                        help="component ABI; defaults to the native host with --apelod")
    parser.add_argument("--cc", help="C compiler for the component build")
    parser.add_argument("--apelod", type=Path, help="test an installed converter without rebuilding it")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--predecessor-apelod", type=Path,
                        help="also verify exact legacy defects and unchanged valid bytes")
    parser.add_argument("--stdout-error-device", type=Path,
                        help="optional write-failing stdout device, such as /dev/full on Linux")
    parser.add_argument("--case", action="append", default=[], help="run only this case (repeatable)")
    parser.add_argument("--output", type=Path, default=Path(".obj/apelod.json"))
    args = parser.parse_args()
    if args.apelod and (args.cc or args.sanitize):
        parser.error("--apelod is separate from --cc and --sanitize")
    if not args.apelod and not args.cc:
        parser.error("provide --cc or --apelod")
    if args.model is None:
        if not args.apelod:
            parser.error("component builds require --model")
        sizes = (ctypes.sizeof(ctypes.c_long), ctypes.sizeof(ctypes.c_void_p))
        args.model = next((name for name in ("lp64", "llp64") if MODELS[name] == sizes), None)
        if args.model is None:
            parser.error("provide --model for this installed converter's host")
    wasm = args.model == "wasm32"
    sources = [Path(__file__).resolve(), ROOT / "util/amisc/apelod.c", ROOT / "h/out.h"]
    before = {str(path.relative_to(ROOT)): sha256(path.read_bytes()) for path in sources}
    report = {"model": args.model, "runner": platform.platform(), "sanitized": args.sanitize,
              "source_sha256": before, "mode": "installed" if args.apelod else "component",
              "status": "running", "checks": {}}
    with tempfile.TemporaryDirectory(prefix="ack-apelod-") as tmp:
        work = Path(tmp).resolve()
        if args.apelod:
            target = args.apelod.resolve()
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
            target = work / ("apelod.js" if wasm else "apelod.exe")
            subprocess.run([args.cc, *flags, "util/amisc/apelod.c", "-o", str(target)],
                           cwd=ROOT, check=True, timeout=180)
        paths = [target, target.with_suffix(".wasm")] if wasm else [target]
        binaries = {path.name: sha256(path.read_bytes()) for path in paths}
        report["converter_sha256"] = binaries
        try:
            exercise(work, ["node", str(target)] if wasm else [str(target)],
                     report["checks"], selected=args.case,
                     stdout_error_device=args.stdout_error_device)
            if args.predecessor_apelod:
                predecessor = args.predecessor_apelod.resolve()
                old_paths = [predecessor, predecessor.with_suffix(".wasm")] if wasm else [predecessor]
                old_binaries = {path.name: sha256(path.read_bytes()) for path in old_paths}
                report["predecessor_sha256"] = old_binaries
                report["predecessor_checks"] = {}
                predecessor_checks(work, ["node", str(predecessor)] if wasm else [str(predecessor)],
                                   report["predecessor_checks"])
                if old_binaries != {path.name: sha256(path.read_bytes()) for path in old_paths}:
                    raise ValueError("predecessor changed during the regression")
            if binaries != {path.name: sha256(path.read_bytes()) for path in paths}:
                raise ValueError("converter changed during the regression")
            after = {str(path.relative_to(ROOT)): sha256(path.read_bytes()) for path in sources}
            if before != after:
                raise ValueError("source changed during the regression")
            report.update(status="passed", source_unchanged=True, converter_unchanged=True)
        except Exception as error:
            report.update(status="failed", error=str(error))
    report["count"] = len(report["checks"])
    report["predecessor_count"] = len(report.get("predecessor_checks", {}))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{args.model}: apelod {report['status']} {report['count']} cases ({report['mode']})")
    if "error" in report:
        print(report["error"])
    return int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
