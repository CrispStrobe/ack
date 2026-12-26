#!/usr/bin/env python3
"""Check ACK archive padding against independently encoded format expectations.

Run with --aal PATH. No target compiler is needed: raw members exercise the
unindexed path used by EM libraries, and hand-encoded ACK absolute symbols
exercise native object indexing. --output keeps a JSON receipt and the original
and expected archive bytes, including when a control fails.
"""

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile


@dataclass(frozen=True)
class Member:
    name: str
    data: bytes
    symbol: str = ""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def object_member(name, symbol):
    """One defined external absolute symbol, using h/out.h's disk format."""
    strings = symbol.encode("ascii") + b"\0"
    header = struct.pack("<6H2I", 0x0202, 0, 0, 0, 0, 1, 0, len(strings))
    entry = struct.pack("<IHHI", 32, 0x0081, 0, 0x1234)
    return Member(name, header + entry + strings, symbol)


def expected_archive(members):
    """Encode the documented format, without reading the archive under test.

    Archive longs use high 16-bit word first, each word little-endian. Object
    and ranlib longs are little-endian. Header timestamps/ownership/modes are
    outside this test's contract and are set to zero in the comparison copy.
    """
    symbols = [member for member in members if member.symbol]
    strings = b"".join(member.symbol.encode("ascii") + b"\0" for member in symbols)
    strings += b"\0" * (len(strings) % 2)
    index_size = 8 + 8 * len(symbols) + len(strings)
    position = 2 + (26 + index_size if symbols else 0)
    string_offset = 0
    index = struct.pack("<I", len(symbols))
    for member in members:
        if member.symbol:
            index += struct.pack("<II", string_offset, position)
            string_offset += len(member.symbol) + 1
        position += 26 + len(member.data) + len(member.data) % 2
    index += struct.pack("<I", len(strings)) + strings
    entries = ([Member("__.SYMDEF", index)] if symbols else []) + list(members)
    data = bytearray(struct.pack("<H", 0o177454))
    headers, padding = [], []
    for member in entries:
        headers.append(len(data))
        name = member.name.encode("ascii")[:14]
        size = len(member.data)
        data += name.ljust(14, b"\0") + b"\0" * 8
        data += struct.pack("<HH", size >> 16, size & 0xFFFF)
        data += member.data
        if size % 2:
            padding.append({"member": member.name, "offset": len(data)})
            data += b"\0"
    return bytes(data), headers, padding


def tool_path(value):
    path = Path(value).resolve()
    if not path.is_file() and path.with_suffix(".exe").is_file():
        path = path.with_suffix(".exe")
    if not path.is_file():
        found = shutil.which(value)
        if not found:
            raise RuntimeError("tool not found: " + value)
        path = Path(found).resolve()
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aal", default=".obj/staging/bin/aal")
    parser.add_argument("--output", type=Path,
                        default=Path(".obj/em-library-reproducibility/padding"))
    args = parser.parse_args()
    aal = tool_path(args.aal)
    args.output.mkdir(parents=True, exist_ok=True)
    receipt = {"schemaVersion": 1, "aal": str(aal), "aalSha256": sha(aal.read_bytes()),
               "testSha256": sha(Path(__file__).read_bytes()), "status": "running",
               "controls": [], "commands": []}

    def retain(name, suffix, data):
        path = args.output / (name + suffix)
        path.write_bytes(data)
        return {"path": path.name, "bytes": len(data), "sha256": sha(data)}

    def finish():
        failed = [control["name"] for control in receipt["controls"] if control["status"] != "passed"]
        receipt["status"] = "failed" if failed else "passed"
        receipt["passed"] = len(receipt["controls"]) - len(failed)
        receipt["failed"] = len(failed)
        (args.output / "summary.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(f"{receipt['status'].upper()}: {receipt['passed']}/{len(receipt['controls'])} archive padding controls")
        if failed:
            print("Failed: " + ", ".join(failed))
        return bool(failed)

    with tempfile.TemporaryDirectory(prefix="aal-padding-") as temporary:
        work = Path(temporary)
        env = os.environ | {"TMP": str(work), "TMPDIR": str(work)}

        def run(options, archive, operands, cwd, control=None):
            command = [str(aal), options, str(archive), *operands]
            label = cwd.name + "-" + options
            record = {"command": command, "cwd": str(cwd), "exitCode": None, "timedOut": False}
            try:
                result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=30)
                stdout, stderr = result.stdout, result.stderr
                record.update(exitCode=result.returncode, status="passed" if result.returncode == 0 else "failed")
            except subprocess.TimeoutExpired as error:
                stdout, stderr = error.stdout or b"", error.stderr or b""
                record.update(status="timeout", timedOut=True, error=str(error))
            except OSError as error:
                stdout, stderr = b"", b""
                record.update(status="spawn-error", error=str(error))
            record["stdout"] = retain(label, ".stdout", stdout)
            record["stderr"] = retain(label, ".stderr", stderr)
            if archive.is_file():
                record["archive"] = retain(label, ".archive.a", archive.read_bytes())
            receipt["commands"].append(record)
            if record["status"] != "passed":
                receipt["controls"].append({"name": control or cwd.name, "status": "failed",
                                             "commandIndex": len(receipt["commands"]) - 1,
                                             "error": record.get("error", f"aal exited {record['exitCode']}")})
                # Finalize before TemporaryDirectory removes the failed command's
                # workspace, including when subprocess.run raised an exception.
                raise SystemExit(finish())
            return result

        def check_archive(name, options, members, *, initial=None, operands=None,
                          legacy_padding=False, unpadded_final=False):
            directory = work / name
            directory.mkdir()
            archive = directory / "library.a"
            if initial is not None:
                before, headers, pads = expected_archive(initial)
                before = bytearray(before)
                for offset in headers:
                    before[offset + 20:offset + 22] = struct.pack("<H", 0o644)
                if legacy_padding:
                    for pad in pads:
                        before[pad["offset"]] = 0xA5
                if unpadded_final:
                    assert pads and pads[-1]["offset"] == len(before) - 1
                    del before[-1]
                archive.write_bytes(before)
                retain(name, ".before.a", before)
            for member in members:
                (directory / member.name).write_bytes(member.data)
            arguments = operands if operands is not None else [member.name for member in members]
            if "F" in options:
                (directory / "members.txt").write_text("\n".join(arguments) + "\n")
                arguments = ["members.txt"]
            result = run(options, archive, arguments, directory)
            actual = archive.read_bytes()
            expected, headers, pads = expected_archive(members)
            normalized = bytearray(actual)
            # Use fixture-derived offsets, never sizes or offsets decoded from
            # the result. A broken header or missing pad cannot move this mask.
            for offset in headers:
                if offset + 22 <= len(normalized):
                    normalized[offset + 14:offset + 22] = b"\0" * 8
            differences = [i for i in range(max(len(expected), len(normalized)))
                           if expected[i:i + 1] != normalized[i:i + 1]]
            passed = not differences
            receipt["controls"].append({
                "name": name, "options": options, "status": "passed" if passed else "failed",
                "bytes": len(actual), "expectedBytes": len(expected),
                "sha256": sha(actual), "normalizedSha256": sha(normalized),
                "expectedSha256": sha(expected), "differentByteCount": len(differences),
                "firstDifferences": [{"offset": i, "expected": expected[i:i + 1].hex(),
                                      "actual": normalized[i:i + 1].hex()}
                                     for i in differences[:16]],
                "padding": [pad | {"actual": actual[pad["offset"]:pad["offset"] + 1].hex()}
                            for pad in pads],
                "members": [{"name": member.name, "bytes": len(member.data),
                             "sha256": sha(member.data), "symbol": member.symbol}
                            for member in members],
                "stdout": result.stdout.decode(errors="replace"),
                "stderr": result.stderr.decode(errors="replace"),
            })
            retain(name, ".actual.a", actual)
            retain(name, ".expected.a", expected)
            retain(name, ".normalized.a", normalized)

        empty = Member("empty.m", b"")
        odd = Member("odd.m", b"a\nc")
        one = Member("one.m", b"x")
        even = Member("even.m", b"12")
        seed = Member("seed.m", b"\xA5" * 64)
        short = [seed, empty, odd, one, even]
        check_archive("create-short", "qc", short)
        check_archive("create-member-list", "qcF", short)
        check_archive("create-other-history", "qc", [Member(seed.name, b"\x5A" * 64), odd])
        check_archive("create-empty", "qc", [empty])
        check_archive("create-large-odd-alone", "qc", [Member("large.m", b"\xC3" * 10241)])
        # Both sides of the I/O block boundary, including multiple blocks and
        # a length whose nonzero high word checks the archive's PDP-11 encoding.
        boundaries = [Member("n%d.m" % size, bytes([value]) * size)
                      for size, value in [(10240, 0x91), (10239, 0x92), (10240, 0x93),
                                          (10241, 0x94), (20481, 0x95), (65537, 0x96)]]
        # Unique archive member names retain both separate 10240-byte inputs.
        boundaries[2] = Member("even-block.m", boundaries[2].data)
        check_archive("create-boundaries", "qc", boundaries)
        check_archive("append-legacy", "qc", [seed, odd, even],
                      initial=[seed, odd], operands=[even.name], legacy_padding=True)
        check_archive("replace-and-copy", "rc", [one, odd],
                      initial=[Member(one.name, seed.data), odd], operands=[one.name],
                      legacy_padding=True)
        check_archive("delete-to-odd-final", "d", [seed, odd],
                      initial=[seed, odd, even], operands=[even.name], legacy_padding=True)
        check_archive("rewrite-final-padding", "d", [seed, odd],
                      initial=[seed, odd], operands=["absent.m"])
        check_archive("rewrite-unpadded-legacy", "d", [seed, odd],
                      initial=[seed, odd], operands=["absent.m"], unpadded_final=True)

        first = object_member("first.o", "firstnative")
        last = object_member("last.o", "last")
        indexed = [seed, first, odd, empty, last]
        check_archive("indexed-create", "qc", indexed)
        check_archive("indexed-member-list", "qcF", indexed)
        check_archive("indexed-append", "qc", indexed,
                      initial=indexed[:-1], operands=[last.name], legacy_padding=True)
        replacement = object_member(first.name, "replacement-long")
        check_archive("indexed-replace", "rc", [seed, replacement, odd, empty, last],
                      initial=indexed, operands=[first.name], legacy_padding=True)
        check_archive("indexed-delete", "d", [seed, odd, empty, last],
                      initial=indexed, operands=[first.name], legacy_padding=True)

        # Both exports must keep distinct index offsets even though the
        # on-disk names coincide and a single lookup selects the first.
        left = object_member("abcdefghijklmn-left.o", "left")
        right = object_member("abcdefghijklmn-right.o", "right")
        check_archive("indexed-collision", "qc", [left, right])
        directory = work / "indexed-collision"
        archive = directory / "library.a"
        listing = run("t", archive, [], directory)
        selected = run("p", archive, [right.name], directory)
        passed = (listing.stdout.splitlines() == [b"abcdefghijklmn"] * 2
                  and selected.stdout == left.data)
        receipt["controls"].append({"name": "collision-lookup",
            "status": "passed" if passed else "failed"})

        directory = work / "replace-if-newer"
        directory.mkdir()
        archive = directory / "library.a"
        baseline_date = 1700000100
        original = {"older.m": b"old-archive", "equal.m": b"equal-archive", "newer.m": b"new-archive"}
        for name, data in original.items():
            source = directory / name
            source.write_bytes(data)
            os.utime(source, (baseline_date, baseline_date))
        run("qc", archive, list(original), directory)
        for name, delta in (("older.m", -100), ("equal.m", 0), ("newer.m", 100), ("added.m", -200)):
            source = directory / name
            source.write_bytes(name.encode("ascii"))
            os.utime(source, (baseline_date + delta, baseline_date + delta))
        run("ru", archive, [*original, "added.m"], directory)
        expected = {"older.m": original["older.m"], "equal.m": original["equal.m"],
                    "newer.m": b"newer.m", "added.m": b"added.m"}
        for name, data in expected.items():
            control = "replace-if-newer-" + name
            probe = work / control
            probe.mkdir()
            result = run("p", archive, [name], probe, control)
            receipt["controls"].append({"name": control,
                "status": "passed" if result.stdout == data else "failed"})

        directory = work / "replace-missing-source"
        directory.mkdir()
        archive = directory / "library.a"
        (directory / first.name).write_bytes(first.data)
        (directory / last.name).write_bytes(last.data)
        run("qc", archive, [first.name, last.name], directory)
        (directory / last.name).write_bytes(replacement.data)
        result = run("r", archive, ["missing/" + first.name, last.name], directory)
        contents = run("p", archive, [first.name, last.name], directory, "replace-missing-source")
        passed = b"cannot find" in result.stderr and contents.stdout == first.data + replacement.data
        receipt["controls"].append({"name": "replace-missing-source",
            "status": "passed" if passed else "failed"})

        directory = work / "replace-directory-source"
        directory.mkdir()
        archive = directory / "library.a"
        (directory / odd.name).write_bytes(odd.data)
        run("qc", archive, [odd.name], directory)
        before = archive.read_bytes()
        (directory / odd.name).unlink()
        (directory / odd.name).mkdir()
        result = run("ru", archive, [odd.name], directory)
        passed = b"is a directory" in result.stderr and archive.read_bytes() == before
        receipt["controls"].append({"name": "replace-directory-source",
            "status": "passed" if passed else "failed"})

        directory = work / "signed-dates"
        directory.mkdir()
        archive = directory / "dates.a"
        legacy = Member("legacy.m", b"legacy")
        legacy_date = -15897600
        before, headers, _ = expected_archive([legacy])
        before = bytearray(before)
        date_offset = headers[0] + 14
        before[date_offset:date_offset + 4] = struct.pack("<HH", (legacy_date >> 16) & 0xFFFF,
                                                         legacy_date & 0xFFFF)
        owner = headers[0] + 18
        before[owner:owner + 2] = bytes([128, 255])
        archive.write_bytes(before)
        result = run("tv", archive, [], directory, "legacy-negative-date")
        listed = b"1969 " in result.stdout or b"seconds -15897600 " in result.stdout
        receipt["controls"].append({"name": "legacy-negative-date",
            "status": "passed" if listed and archive.read_bytes() == before else "failed"})

        unsigned_ids = b"128/255" in result.stdout.split()

        future = directory / "future.m"
        future.write_bytes(b"first")
        latest = 2**31 - 1
        future_date = latest + 100
        os.utime(future, (future_date, future_date))
        if future.stat().st_mtime < future_date:
            raise RuntimeError("test filesystem cannot store the post-2038 input timestamp")
        run("qc", archive, [future.name], directory, "future-date-clamped")
        result = archive.read_bytes()
        encoded = struct.pack("<HH", latest >> 16, latest & 0xFFFF)
        future_date_offset = len(before) + 14
        preserved = result[date_offset:date_offset + 4] == before[date_offset:date_offset + 4]
        receipt["controls"].append({"name": "legacy-owner-bytes",
            "status": "passed" if unsigned_ids and result[owner:owner + 2] == bytes([128, 255])
                      else "failed"})
        clamped = result[future_date_offset:future_date_offset + 4] == encoded
        receipt["controls"].append({"name": "future-date-clamped",
            "status": "passed" if preserved and clamped else "failed"})

        future.write_bytes(b"second")
        os.utime(future, (future_date + 100, future_date + 100))
        run("ru", archive, [future.name], directory, "equal-at-date-limit")
        receipt["controls"].append({"name": "equal-at-date-limit",
            "status": "passed" if archive.read_bytes() == result else "failed"})

        # Reading old nonzero pads must still return only member bytes and must
        # leave the original archive alone, including its nonzero padding.
        directory = work / "read-legacy"
        directory.mkdir()
        expected, headers, pads = expected_archive(indexed)
        legacy = bytearray(expected)
        for offset in headers:
            legacy[offset + 20:offset + 22] = struct.pack("<H", 0o644)
        for pad in pads:
            legacy[pad["offset"]] = 0xA5
        archive = directory / "legacy.a"
        archive.write_bytes(legacy)
        run("x", archive, [], directory, "extract-without-padding")
        extracted = all((directory / member.name).read_bytes() == member.data for member in indexed)
        receipt["controls"].append({"name": "extract-without-padding",
            "status": "passed" if extracted and archive.read_bytes() == legacy else "failed"})
        result = run("p", archive, [odd.name, last.name], directory, "print-without-padding")
        receipt["controls"].append({"name": "print-without-padding",
            "status": "passed" if result.stdout == odd.data + last.data
            and archive.read_bytes() == legacy else "failed"})

    return finish()


if __name__ == "__main__":
    raise SystemExit(main())
