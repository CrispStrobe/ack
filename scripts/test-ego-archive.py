#!/usr/bin/env python3
"""Check compact-library headers, member bounds and EGO's host I/O handling.

Only the two real reader translation units are compiled. Tiny archives and a
translated ftell/fseek origin cover LONG_MAX without allocating large files.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"lp64": (8, 8), "llp64": (4, 8), "wasm32": (4, 4)}
SOURCES = ("util/ego/ic/ic_lib.c", "util/ego/ic/ic_io.c")
MAGIC = struct.pack("<H", 173)
ARCHIVE = struct.pack("<H", 0o177545)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def headers(work):
    # Use the same tables as the ordinary Lua header generators. No compiler
    # build or Lua installation is needed for this isolated host-width probe.
    sections = (ROOT / "h/em_table").read_text().strip().split("\n\n")
    specs = {name: int(number) for name, number in (row.split() for row in sections[0].splitlines())}
    pseudos = {row.split()[0]: specs["fpseu"] + int(row.split()[1])
               for row in sections[1].splitlines()}
    specs["lpseu"] = specs["fpseu"] + len(pseudos) - 1
    specs["lmnem"] = specs["fmnem"] + len(sections[2].splitlines()) - 1
    for name, prefix, values in (("em_spec.h", "sp_", specs), ("em_pseu.h", "ps_", pseudos)):
        (work / name).write_text("".join(f"#define {prefix}{key} {value}\n" for key, value in values.items()))
    assert specs["magic"] == 173 and specs["zcst0"] == 120 and pseudos["mes"] == 159


def build(args, work, baseline=False):
    directory = work / ("baseline" if baseline else "current")
    directory.mkdir()
    sources = [ROOT / path for path in SOURCES]
    if baseline:
        sources = []
        for path in SOURCES:
            copy = directory / Path(path).name
            copy.write_bytes(subprocess.check_output(["git", "show", f"{args.baseline_ref}:{path}"], cwd=ROOT))
            sources.append(copy)
    width, pointer = MODELS[args.model]
    model = work / "model.h"
    model.write_text(f'_Static_assert(sizeof(long) == {width}, "wrong host long width");\n'
                     f'_Static_assert(sizeof(void*) == {pointer}, "wrong host pointer width");\n')
    flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-DNORETURN=_Noreturn",
             "-I" + str(work), "-Ih", "-Iutil", "-Iutil/ego/ic", "-Imodules/h",
             "-include", str(model), '-DIC_LIB_SOURCE="' + sources[0].as_posix() + '"']
    if args.sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    if args.model == "wasm32":
        flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
    target = directory / ("probe.js" if args.model == "wasm32" else "probe.exe")
    command = [args.cc, *flags, "tests/host/ego-archive.c", str(sources[1]), "-o", str(target)]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode:
        raise RuntimeError("probe build failed: " + result.stderr)
    return ["node", str(target)] if args.model == "wasm32" else [str(target)]


def header(name="item.m", size=0, date=0):
    return struct.pack("<14sHHBBHHH", name.encode(), (date >> 16) & 65535, date & 65535,
                       128, 255, 0o644, (size >> 16) & 65535, size & 65535)


def member(name, symbol, *, data=False, tail=b""):
    symbol = symbol.encode()
    payload = MAGIC + bytes((159, 128, 244 if data else 249, 120 + len(symbol))) + symbol + b"\xff" + tail
    return name, payload


def archive(items, final_pad=True):
    result = bytearray(ARCHIVE)
    for index, (name, payload) in enumerate(items):
        result += header(name, len(payload), -2147483648) + payload
        if len(payload) % 2 and (final_pad or index != len(items) - 1):
            result += b"\0"
    return bytes(result)


def module_line(name, payload):
    value = 0
    for byte in payload[2:]:
        value = (value * 33 + byte) & 0xffffffff
    return f"module {name} {len(payload)} {value:08x}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--cc", required=True)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--baseline-ref", help="also demonstrate the pre-fix behavior at this Git revision")
    parser.add_argument("--output", type=Path, default=Path(".obj/ego-archive.json"))
    args = parser.parse_args()
    report = {"model": args.model, "sanitized": args.sanitize, "passed": False, "checks": [],
              "sources": {path: digest((ROOT / path).read_bytes()) for path in
                          (*SOURCES, "tests/host/ego-archive.c", "scripts/test-ego-archive.py", "h/em_table")},
              "compiler": subprocess.check_output([args.cc, "--version"], text=True).splitlines()[0]}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve()
            headers(work)
            command = build(args, work)

            def run(label, mode, inputs, output="", error="", runner=None, record=True):
                result = subprocess.run([*(runner or command), mode, *inputs], cwd=work,
                                        capture_output=True, text=True, timeout=10)
                stdout, stderr = result.stdout.replace("\r\n", "\n"), result.stderr.replace("\r\n", "\n")
                expected_error = "EGO archive: " + error + "\n" if error else ""
                ok = (result.returncode == int(bool(error)) and stdout == output and stderr == expected_error)
                if record:
                    report["checks"].append({"name": label, "passed": ok, "exit": result.returncode,
                                              "stdout": stdout, "stderr": stderr})
                    if not ok:
                        raise ValueError(f"{label}: expected {output!r}, {expected_error!r}; got {result}")
                return result, ok

            sample = work / "header.bin"
            for date in (-2**31, -65537, -1, 0, 32768, 2**31 - 1):
                for size in (0, 1, 2**31 - 1):
                    sample.write_bytes(header(size=size, date=date))
                    run(f"header-{date}-{size}", "header", [sample.name],
                        output=f"date {date} size {size} uid 128 gid 255 mode 420\n")
            for size in (-2**31, -65537, -1):
                sample.write_bytes(header(size=size))
                run(f"negative-size-{size}", "header", [sample.name], error="negative archive member size")
            for length in range(26):
                sample.write_bytes(header()[:length])
                run(f"header-length-{length}", "header", [sample.name],
                    output="eof\n" if length == 0 else "", error="truncated archive header" if length else "")
            run("header-read-error", "header-read-error", [sample.name], error="cannot read archive header")
            (work / "boundary.bin").write_bytes(MAGIC + b"\xa5Z")
            run("repeated-member-eof", "boundary", ["boundary.bin"], output="boundary 165 264 264 90\n")

            skipped = member("skip.m", "unused", tail=b"xy")
            defined = member("defined.m", "defined")
            selected = member("select.m", "wanted", tail=b"x")
            selected_data = member("data.m", "wanted_data", data=True)
            seed = MAGIC + b"seed"
            (work / "seed.m").write_bytes(seed)
            (work / "first.ma").write_bytes(archive([skipped, selected, defined, selected_data]))
            expected = module_line(*selected) + module_line(*selected_data)
            run("archive-first", "traverse", ["first.ma"], output=expected)
            run("ordinary-then-archive", "traverse", ["seed.m", "first.ma"], output=module_line("seed.m", seed) + expected)
            # MES ms_ext advertises numeric data labels as unsigned identifiers.
            for number in (255, 40000, 65535):
                label = bytes((242, number)) if number < 256 else bytes((243,)) + struct.pack("<H", number)
                payload = MAGIC + bytes((159, 128)) + label + b"\xff"
                (work / "label.ma").write_bytes(archive([("label.m", payload)]))
                run(f"data-label-{number}", "traverse", ["label.ma"], output=module_line("label.m", payload))
            for token, width in ((240, 1), (241, 2), (242, 1), (243, 2)):
                for length in range(width):
                    payload = MAGIC + bytes((159, 128, token)) + b"\xff" * length
                    (work / "label.ma").write_bytes(archive([("label.m", payload)]))
                    run(f"short-label-{token}-{length}", "traverse", ["label.ma"],
                        error="unexpected end of EM label")
            for value in (b"", b"abc", b"\x00\xff\x80"):
                # Strings carry a length and raw bytes; numeric constants
                # instead carry their value width, string length and bytes.
                payload = MAGIC + bytes((159, 126, 250, 120 + len(value))) + value + b"\xff" + selected[1][2:]
                (work / "message.ma").write_bytes(archive([("string.m", payload)]))
                run(f"string-message-{value.hex()}", "traverse", ["message.ma"], output=module_line("string.m", payload))
            for token in (251, 252, 253):
                payload = MAGIC + bytes((159, 126, token, 124, 123)) + b"123\xff" + selected[1][2:]
                (work / "message.ma").write_bytes(archive([("number.m", payload)]))
                run(f"numeric-message-{token}", "traverse", ["message.ma"], output=module_line("number.m", payload))
            # Select an odd final member to check both historical padding forms.
            odd = member("odd.m", "wanted")
            assert len(odd[1]) % 2
            for padded in (True, False):
                (work / "last.ma").write_bytes(archive([odd], final_pad=padded))
                run(f"final-pad-{padded}", "traverse", ["last.ma"], output=module_line(*odd))
                run(f"two-archives-{padded}", "traverse", ["first.ma", "last.ma"], output=expected + module_line(*odd))
            (work / "empty.ma").write_bytes(ARCHIVE)
            run("empty-archive", "traverse", ["empty.ma"])
            (work / "bad.ma").write_bytes(ARCHIVE + b"x")
            run("short-trailing-header", "traverse", ["bad.ma"], error="truncated archive header")
            for size in (0, 1, -1, 2**31 - 1):
                (work / "bad.ma").write_bytes(ARCHIVE + header(size=size))
                error = ("negative archive member size" if size < 0 else
                         "archive member exceeds host file offsets" if size == 2**31 - 1 and args.model != "lp64" else
                         "truncated archive member" if size else "unexpected EOF in EM input")
                run(f"member-size-{size}", "traverse", ["bad.ma"], error=error)
            for payload, error in (
                (MAGIC + bytes((159, 122)), "unterminated archive message"),
                (MAGIC + bytes((159, 122, 251, 124, 119)), "negative string length in archive message"),
                (MAGIC + bytes((159, 122, 251, 124, 245)) + struct.pack("<h", 32767), "unexpected end of EM string"),
                (MAGIC + bytes((159, 128, 249, 119)), "illegal EM identifier length"),
                (MAGIC + bytes((159, 128, 249, 125)) + b"ab", "unexpected end of EM identifier"),
            ):
                (work / "bad.ma").write_bytes(archive([("bad.m", payload)]))
                run(error, "traverse", ["bad.ma"], error=error)
            # Keep physical bytes tiny while placing the last member at LONG_MAX.
            (work / "limit.ma").write_bytes(archive([odd], final_pad=False))
            run("last-host-offset", "near-limit", ["limit.ma"], output=module_line(*odd))
            data = bytearray((work / "limit.ma").read_bytes())
            data[24:28] = struct.pack("<HH", 0, len(odd[1]) + 1)
            (work / "limit.ma").write_bytes(data)
            run("past-host-offset", "near-limit", ["limit.ma"], error="archive member exceeds host file offsets")
            for operation, numbers, error in (("tell", range(1, 5), "cannot determine archive position"),
                                              ("seek", range(1, 6), "cannot seek in archive")):
                for number in numbers:
                    run(f"{operation}-failure-{number}", f"{operation}-{number}", ["first.ma"],
                        error="cannot determine archive size" if operation == "seek" and number == 1 else error)
            run("archive-read-error", "read-error", ["first.ma"], error="cannot read archive header")

            if args.baseline_ref:
                baseline = build(args, work, baseline=True)
                report["baseline"] = {"revision": args.baseline_ref, "checks": []}
                sample.write_bytes(header(date=-1))
                cases = [("signed-header", "header", [sample.name], "date -1 size 0 uid 128 gid 255 mode 420\n", ""),
                         ("stable-eof", "boundary", ["boundary.bin"], "boundary 165 264 264 90\n", ""),
                         ("archive-first", "traverse", ["first.ma"], expected, "")]
                for label, mode, inputs, output, error in cases:
                    result, ok = run(label, mode, inputs, output, error, runner=baseline, record=False)
                    valid_failure = (
                        (label == "signed-header" and ("date 4294967295" in result.stdout or "left shift" in result.stderr))
                        or (label == "stable-eof" and result.stdout == "boundary 165 264 256 -1\n")
                        or (label == "archive-first" and "wrong archive magic number: -1" in result.stderr))
                    if ok or not valid_failure:
                        raise ValueError(f"baseline did not reproduce {label}: {result}")
                    report["baseline"]["checks"].append({"name": label, "exit": result.returncode,
                                                          "stdout": result.stdout, "stderr": result.stderr})
            report["passed"] = True
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{args.model}: {len(report['checks'])} compact-library checks passed")


if __name__ == "__main__":
    main()
