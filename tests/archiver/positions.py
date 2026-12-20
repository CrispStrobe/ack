#!/usr/bin/env python3
"""Check the archiver's padded member positions with real files and short headers."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from padding import Member, expected_archive, object_member


ROOT = Path(__file__).resolve().parents[2]


def build(args, work, name):
    wasm = args.model == "wasm32"
    target = work / (name + (".js" if wasm else ".exe"))
    flags = ["-std=gnu11", "-O2", "-Ih", "-Imodules/src/object", "-Imodules/src/system",
             "-Imodules/h", "-Imodules/src/data"]
    source = "tests/archiver/ranlib.c" if name == "ranlib" else "util/arch/archiver.c"
    if name != "arch":
        flags.append("-DAAL")
    if args.sanitize:
        flags.extend(["-fsanitize=undefined", "-fno-sanitize-recover=all"])
    if wasm:
        flags.extend(["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sNODERAWFS=1"])
    model = work / "long.h"
    width = 8 if args.model == "lp64" else 4
    model.write_text(f'_Static_assert(sizeof(long) == {width}, "wrong host width");\n')
    objects = ("rd", "rd_bytes", "rd_unsig2", "rd_arhdr", "wr_int2", "wr_int4",
               "wr_bytes", "wr_arhdr", "wr_ranlib")
    system = ("basename", "maketempfile", "setbinarymode", "tmpdir")
    subprocess.run([args.cc, *flags, "-include", model, source,
                    *(f"modules/src/object/{c}.c" for c in objects),
                    *(f"modules/src/system/{c}.c" for c in system),
                    "modules/src/data/astring.c", "-o", target], cwd=ROOT, check=True, timeout=180)
    return ["node", target] if wasm else [target]


def check(command, work, model, indexed):
    archive = work / "input.a"
    env = os.environ | {"TMPDIR": str(work), "TMP": str(work)}
    checks = 0

    def run(op, *names, output=b"", error=b""):
        nonlocal checks
        r = subprocess.run([*command, op, archive.name, *names], cwd=work, env=env,
                           capture_output=True, timeout=20)
        if (r.returncode != int(bool(error)) or r.stdout.replace(b"\r\n", b"\n") != output
                or r.stderr.replace(b"\r\n", b"\n") != error):
            raise ValueError(f"expected stdout {output!r} and stderr {error!r}, got {r}")
        checks += 1

    obj = object_member("item.o", "ab")
    tail = Member("tail.m", b"end")
    encoded, _, _ = expected_archive([obj, tail])
    for index_size in (19, 20):
        # "ab\0" plus one byte: inside the string table or outside the
        # member as archive padding. The first object stays at byte 48.
        data = bytearray(encoded)
        struct.pack_into("<HH", data, 24, 0, index_size)
        struct.pack_into("<I", data, 40, index_size - 16)
        archive.write_bytes(data)
        run("t", output=b"item.o\ntail.m\n")
        # Reading an archive must work even without a writable staging directory.
        env["TMPDIR"] = env["TMP"] = str(work / "absent")
        run("t", "tail.m", output=b"tail.m\n")
        run("p", "item.o", output=obj.data)
        if archive.read_bytes() != data or list(work.glob("ack.aal-*.dat")):
            raise ValueError("read-only traversal changed the input or left a temporary file")
        env["TMPDIR"] = env["TMP"] = str(work)
        run("d", "tail.m", output=b"d - tail.m\n")
        if indexed:
            expected, headers, _ = expected_archive([obj])
        else:
            expected, headers, _ = expected_archive([Member(obj.name, obj.data)])
            expected = struct.pack("<H", 0o177545) + expected[2:]
        actual = bytearray(archive.read_bytes())
        for offset in headers:
            actual[offset + 14:offset + 22] = bytes(8)  # date, uid, gid, mode
        if actual != expected:
            raise ValueError(f"incorrect rewrite after a {index_size}-byte index")
        run("t", output=b"item.o\n")
        (work / tail.name).write_bytes(tail.data)
        run("q", tail.name)
        run("p", tail.name, output=tail.data)

    # Only the header is needed to test a seek. The payload begins at 28.
    for member in (b"__.SYMDEF", b"item.o"):
        for size in (-1, 2**31 - 30, 2**31 - 29, 2**31 - 1):
            archive.write_bytes(struct.pack("<H14s8xHH", 0o177454, member,
                                            (size >> 16) & 65535, size & 65535))
            if size < 0:
                error = b"archive has member with negative size\n"
            elif model != "lp64" and 28 + size + size % 2 >= 2**31:
                error = b"archive member outside host file offsets\n"
            else:
                error = b""
            run("t", error=error, output=b"item.o\n" if member == b"item.o" and not error else b"")
    print(f"{model} {command[-1].name}: {checks} commands and two byte comparisons passed")


def check_ranlib(command, work, model):
    # Two exported names use five bytes plus a pad. Adding the 30-byte
    # index, its header and the magic moves each recorded position by 58.
    archive = work / "input.a"
    before, _, _ = expected_archive([Member("tail.m", b"end")])
    (work / "extra.m").write_bytes(b"x")
    index_error = b"archive symbol index too large\n"
    position_error = b"archive symbol position exceeds signed 32-bit range\n"
    cases = {"last-even": b"", "first-high": position_error, "host-limit": position_error,
             "many-symbols": index_error, "many-strings": index_error,
             "final-extent": b"archive outside host file offsets\n"}
    for case, error in cases.items():
        archive.write_bytes(before)
        result = subprocess.run([*command, case, archive.name, "extra.m"], cwd=work,
                                capture_output=True, timeout=20)
        if (result.returncode != int(bool(error)) or result.stdout
                or result.stderr.replace(b"\r\n", b"\n") != error):
            raise ValueError(f"{case}: unexpected archiver result {result}")
        data = archive.read_bytes()
        if error:
            if data != before:
                raise ValueError(f"{case}: changed the original archive on refusal")
        else:
            # Archive header longs use high word first, index longs are little-endian.
            expected = struct.pack("<HH6i6s", 0, 30, 2, 0, 58, 2, 2**31 - 2, 6, b"a\0ab\0\0")
            if data[2:16] != b"__.SYMDEF".ljust(14, b"\0") or data[24:58] != expected:
                raise ValueError(f"{case}: wrong index bytes {data[:58].hex()}")
    print(f"{model} ranlib: signed position bytes and five non-destructive refusals passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=("lp64", "llp64", "wasm32"))
    parser.add_argument("--cc", required=True)
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        for name in ("aal", "arch"):
            check(build(args, work, name), work, args.model, name == "aal")
        check_ranlib(build(args, work, "ranlib"), work, args.model)
