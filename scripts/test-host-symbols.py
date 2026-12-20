#!/usr/bin/env python3
"""Check ACK's symbol displays on a packed object, including LLP64 hosts."""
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


def fixture():
    # Two specially encoded 8086 section bases, a zero name offset and
    # three distinct offsets into a string table. Symbol values stay 32-bit.
    strings = b"zeta\0alpha\0beta\0"
    header = struct.pack("<6H2I", 0x202, 0, 8, 2, 0, 4, 0, len(strings))
    sections = b"".join(struct.pack("<5I", base, 8, 60, 0, 1)
                        for base in (0x12340000, 0x56780000))
    start = len(header) + len(sections) + 4 * 12
    names = b"".join(struct.pack("<IHHI", offset, kind, 0, value)
                     for offset, kind, value in ((0, 0x102, 0),
                                                 (start, 0x82, 3),
                                                 (start + 5, 0x83, 4),
                                                 (start + 11, 0x81, 0x89abcdef)))
    return header + sections + names + strings


def archive_controls(command, work, data, long_size):
    def header(size, name=b"__.SYMDEF"):
        return struct.pack("<14s8xHH", name, (size >> 16) & 65535, size & 65535)

    def run(payload):
        (work / "members.a").write_bytes(struct.pack("<H", 0o177454) + payload)
        return subprocess.run([*command, "members.a"], cwd=work, timeout=15,
                              capture_output=True, text=True)

    # The odd index must skip its pad byte before reading a real object.
    r = run(header(1) + b"x\0" + header(len(data), b"demo.o") + data)
    if r.returncode or r.stderr or not r.stdout.startswith("\ndemo.o:\n") or "alpha" not in r.stdout:
        raise ValueError(f"wrong archive traversal: {r}")
    r = run(header(1)[:-1])
    if r.stderr.splitlines() != ["read error on members.a"] or r.stdout:
        raise ValueError(f"partially decoded an incomplete member header: {r}")
    # A SYMDEF skip performs only a seek. These 28-byte inputs exercise the
    # host limit without allocating a large file. The first two positive
    # cases cross LONG_MAX on long32 via padding and via addition respectively.
    results = []
    for size in (-1, 2**31 - 1 - 28, 2**31 - 1, 2**31 - 2 - 28):
        r = run(header(size))
        rejected = size < 0 or (28 + size + (size & 1) >= 2**(long_size * 8 - 1))
        expected = ["anm: archive member outside host file offsets"] if rejected else []
        if bool(r.returncode) != rejected or r.stderr.splitlines() != expected or r.stdout:
            raise ValueError(f"wrong archive result for {size}: {r}")
        results.append(dict(size=size, exit=r.returncode, diagnostics=r.stderr.splitlines()))
    return results


def rewind_control(command, work, data, symbols):
    (work / "rewind.o").write_bytes(data)
    result = subprocess.run([*command, "rewind.o", "symbols.o"], cwd=work, timeout=15,
                            capture_output=True, text=True,
                            env=dict(os.environ, ACK_TEST_FAIL_SEEK="0"))
    expected_output = "\nrewind.o:\n\nsymbols.o:\n" + symbols
    expected_error = "anm: cannot rewind rewind.o"
    if (result.returncode != 1 or result.stdout != expected_output
            or result.stderr.splitlines() != [expected_error]):
        raise ValueError(f"expected a failed rewind followed by a symbol listing: {result}")
    return dict(exit=result.returncode, diagnostics=result.stderr.splitlines())


def check(args, work, report):
    report["compiler"] = subprocess.check_output([args.cc, "--version"], text=True).splitlines()[0]
    wasm = args.model == "wasm32"
    long_size, pointer_size = MODELS[args.model]
    model = work / "model.h"
    model.write_text(f'_Static_assert(sizeof(long) == {long_size} && '
                     f'sizeof(void*) == {pointer_size}, "wrong host model");\n', encoding="ascii")
    flags = ["-std=c11", "-O2", "-include", str(model), "-Werror=pointer-to-int-cast",
             "-Werror=int-to-pointer-cast", "-Ih", "-Imodules/src/object"]
    if args.sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    if wasm:
        flags += ["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"]
    data = fixture()
    (work / "symbols.o").write_bytes(data)
    report["sha256"] = hashlib.sha256(data).hexdigest()
    for name in ("anm", "ashow"):
        target = work / (name + (".js" if wasm else ".exe"))
        readers = ("rd", "rd_bytes", "rd_arhdr", "rd_unsig2")
        seek_probe = ["-include", "tests/host/seek-failure.h", "tests/host/seek-failure.c"] if name == "anm" else []
        subprocess.run([args.cc, *flags, *seek_probe, f"util/amisc/{name}.c",
                        *(f"modules/src/object/{src}.c" for src in readers), "-o", str(target)],
                       cwd=ROOT, check=True, timeout=180)
        command = ["node", str(target)] if wasm else [str(target)]
        result = subprocess.run([*command, "symbols.o"], cwd=work, timeout=30,
                                capture_output=True, text=True)
        report[name] = dict(exit=result.returncode, output=result.stdout.splitlines(),
                            diagnostics=result.stderr.splitlines())
        if result.returncode or result.stderr:
            raise ValueError(f"{name} failed: {report[name]}")
        if name == "anm":
            report["archive"] = archive_controls(command, work, data, long_size)
            report["rewind"] = rewind_control(command, work, data, result.stdout)
            # The first named symbol starts at 20 + 2*20 + 12. Its name
            # must begin inside the 16-byte string area and terminate there.
            for change in ("before", "after", "unterminated"):
                bad = bytearray(data)
                if change == "unterminated":
                    bad[-1] = 65
                else:
                    struct.pack_into("<I", bad, 72, len(data) - 17 if change == "before" else len(data))
                (work / "bad.o").write_bytes(bad)
                r = subprocess.run([*command, "bad.o"], cwd=work, timeout=15,
                                   capture_output=True, text=True)
                if r.stderr.splitlines() != ["anm: invalid symbol name in bad.o"] or r.returncode < 0:
                    raise ValueError(f"bad symbol {change}: {r}")
            rows = [line.split() for line in result.stdout.splitlines()]
            expected = ["12340 0 S (NULL)", "56784 1 E alpha",
                        "89abcdef A E beta", "12343 0 E zeta"]
            if rows != [line.split() for line in expected]:
                raise ValueError(f"unexpected anm rows: {rows}")
        else:
            lines = result.stdout.splitlines()
            names = [lines[i + 1].strip() for i, line in enumerate(lines) if line.startswith("Name ")]
            if names != ["no name", "zeta", "alpha", "beta"] or "\tvalue 0x89ABCDEF" not in lines:
                raise ValueError(f"unexpected ashow output: {lines}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=MODELS)
    parser.add_argument("--cc", required=True)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--output", type=Path, default=Path(".obj/host-symbols.json"))
    args = parser.parse_args()
    report = dict(model=args.model, runner=platform.platform(), sanitized=args.sanitize, passed=False)
    try:
        with tempfile.TemporaryDirectory() as work:
            check(args, Path(work).resolve(), report)
        report["passed"] = True
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{args.model}: anm and ashow passed on {report['sha256']}")


if __name__ == "__main__":
    main()
