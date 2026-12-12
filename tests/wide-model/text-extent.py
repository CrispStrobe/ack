#!/usr/bin/env python3
"""Run hand-built narrow loadfiles through em_int's checked operand fetch.

The images are assembled byte by byte here (not by ``em_ass``) so the test can
place an instruction exactly at a procedure or text boundary:

* ``ok``          -- a normal program; its last operand (``ret 0``) ends
                     exactly at DB, the last byte of the text segment;
* ``fragend``     -- the same last-operand-at-the-end shape in a procedure
                     that is followed by another one, so pr_ff < DB;
* ``frag-cross``  -- the last byte of the entry fragment is a two-byte
                     ``loc`` whose operand runs into the next procedure
                     (end < DB): refused as a procedure-fragment crossing;
* ``text-cross``  -- the last byte of the last procedure is a two-byte ``loc``
                     whose operand runs past DB: refused as a text crossing;
* ``escape-cross``-- the last byte of the text is a bare SECONDARY opcode, so
                     its escape byte would be read past DB;
* ``decode-*``    -- big-endian order and sign extension at the dispatch
                     level: the decoded constant becomes the exit status.

For 2/2, 2/4 and 4/4 the same byte image must give the same result.  With
``--baseline`` (an interpreter built before the checked fetch) every case
except ``escape-cross`` must produce the same exit status and the same trap
diagnostic; ``escape-cross`` is excluded because the old path read past the
text allocation, so its old outcome is not defined.

Exit status: 0 pass, 1 failure, 77 interpreter absent.

Usage:
  python3 tests/wide-model/text-extent.py --em-int .obj/w2/staging/lib/ack/em_int \
      --baseline .obj/w2/em_int-before-textfetch
"""

import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

MAGIC = 0x0EAD
MON = bytes([254, 89])  # mon: exit with the value below the request word
CAL1 = 64  # primary 64 is "cal 1"
LOC_S2 = 151  # two-byte signed constant
LOC_S4 = bytes([255, 10])  # tertiary 10: four-byte signed constant
LOC_SN = 154  # one-byte negative shortie
RET_SP = 199  # one-byte return size
TRAP = b'trap "Program counter out of range"'
EXIT = bytes([7, 1]) + MON  # loc 7; loc 1; mon -> exit 7


def image(word, ptr, text, procs, entry=0, nlines=1, flags=0):
    slot = {2: "H", 4: "I"}[ptr]
    data = bytes(8)
    head = struct.pack("<8H", MAGIC, flags, 0, 3, word, ptr, 0, 0)
    head += struct.pack("<8" + slot, len(text), 1, len(procs), entry, nlines, len(data), 0, 0)
    body = text + bytes([2, len(data)]) + data
    body += b"".join(struct.pack("<2" + slot, nloc, ep) for nloc, ep in procs)
    return head + body


def normal():
    """Entry exits 7; the called procedure's ret operand ends exactly at DB."""
    entry = bytes([CAL1]) + EXIT
    return entry + bytes([3]) + bytes([RET_SP, 0]), [(0, 0), (0, len(entry))]


def fragment_end():
    """The same, with a third procedure so the first callee's pr_ff < DB."""
    entry = bytes([CAL1]) + EXIT
    callee = bytes([3]) + bytes([RET_SP, 0])
    return entry + callee + bytes([RET_SP, 0]), [(0, 0), (0, len(entry)), (0, len(entry) + len(callee))]


def fragment_cross():
    """The entry fragment ends in a two-byte loc whose operand is the callee."""
    entry = bytes([CAL1, LOC_S2])
    return entry + bytes([3]) + bytes([RET_SP, 0]), [(0, 0), (0, len(entry))]


def text_cross():
    """The last procedure ends in a two-byte loc whose operand is past DB."""
    entry = bytes([CAL1]) + EXIT
    callee = bytes([3, LOC_S2])
    return entry + callee, [(0, 0), (0, len(entry))]


def escape_cross():
    """The last byte of the text is a bare SECONDARY opcode."""
    entry = bytes([CAL1]) + EXIT
    return entry + bytes([3, 254]), [(0, 0), (0, len(entry))]


DECODES = [
    # name, instruction bytes, exit status
    ("decode-be2", bytes([LOC_S2, 0x01, 0x02]), 2),  # 258, not 513
    ("decode-neg2", bytes([LOC_S2, 0xFF, 0xFD]), 253),  # -3
    ("decode-shortie", bytes([LOC_SN, 0xFE]), 254),  # -2
    ("decode-be4", LOC_S4 + bytes([0x00, 0x00, 0x01, 0x02]), 2),  # 258, not 0
    ("decode-neg4", LOC_S4 + bytes([0xFF, 0xFF, 0xFF, 0xFF]), 255),  # -1
]


def run(interp, path, directory):
    result = subprocess.run([str(interp), str(path)], cwd=directory, capture_output=True, timeout=30)
    mess = Path(directory, "int.mess")
    return result, (mess.read_bytes() if mess.exists() else b"")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--em-int", required=True, type=Path)
    parser.add_argument("--baseline", type=Path, help="interpreter built before the checked fetch")
    parser.add_argument("--output", help="write a JSON report here")
    args = parser.parse_args()

    interp = args.em_int.resolve()
    if not interp.exists():
        print("SKIP interpreter absent: " + str(interp))
        return 77
    baseline = args.baseline.resolve() if args.baseline else None
    if baseline and not baseline.exists():
        print("SKIP baseline absent: " + str(baseline))
        return 77

    work = Path(tempfile.mkdtemp(prefix="em-text-extent-"))
    report = {"interpreter": str(interp), "baseline": str(baseline) if baseline else None, "cases": {}}
    failures = []

    def record(name, ok, detail):
        report["cases"][name] = {"pass": bool(ok), "detail": detail}
        print(("PASS " if ok else "FAIL ") + name + ": " + detail)
        if not ok:
            failures.append(name)

    def compare(name, result, mess, status, warning):
        got_status = result.returncode
        ok = got_status == status and result.stdout == b""
        detail = "exit %d" % got_status
        if status == 1:
            ok = ok and TRAP in result.stderr and ("(Warning %d," % warning).encode() in mess
            detail += " warning %d" % warning
        record(name, ok, detail + ": " + result.stderr.decode(errors="replace").strip()[-120:])

    def baseline_same(name, result, other):
        if baseline is None:
            return
        # The instruction counter in the message is where the trap happened;
        # the fault class, message text and exit status are what must match.
        def strip(r):
            message = re.sub(rb"^.*?\(Fatal error\) \S+: ", b"", r.stderr)
            return re.sub(rb", INR = \d+", b"", message)
        record(
            "baseline/" + name,
            result.returncode == other.returncode and result.stdout == other.stdout
            and strip(result) == strip(other),
            "exit %d/%d" % (result.returncode, other.returncode),
        )

    shapes = [
        ("ok", normal, 7, None),
        ("fragend", fragment_end, 7, None),
        ("frag-cross", fragment_cross, 1, 173),
        ("text-cross", text_cross, 1, 172),
        ("escape-cross", escape_cross, 1, 172),
    ]
    for word, ptr in ((2, 2), (2, 4), (4, 4)):
        for name, build, status, warning in shapes:
            text, procs = build()
            directory = work / ("%s-%d-%d" % (name, word, ptr))
            directory.mkdir()
            path = directory / (name + ".out")
            path.write_bytes(image(word, ptr, text, procs))
            result, mess = run(interp, path, directory)
            compare("%s/%d-%d" % (name, word, ptr), result, mess, status, warning)
            if baseline is not None and name != "escape-cross":
                other, _ = run(baseline, path, directory)
                baseline_same("%s/%d-%d" % (name, word, ptr), result, other)
            elif baseline is not None:
                other, _ = run(baseline, path, directory)
                report["cases"]["baseline/escape-cross/%d-%d" % (word, ptr)] = {
                    "compared": False,
                    "baseline_exit": other.returncode,
                    "detail": "old path read the escape byte past DB; outcome not defined",
                }

        for name, instructions, status in DECODES:
            directory = work / ("%s-%d-%d" % (name, word, ptr))
            directory.mkdir()
            path = directory / (name + ".out")
            path.write_bytes(image(word, ptr, instructions + bytes([1]) + MON, [(0, 0)]))
            result, mess = run(interp, path, directory)
            compare("%s/%d-%d" % (name, word, ptr), result, mess, status, None)
            if baseline is not None:
                other, _ = run(baseline, path, directory)
                baseline_same("%s/%d-%d" % (name, word, ptr), result, other)

    emit(report, args.output)
    if failures:
        print("%d failure(s)" % len(failures))
        return 1
    print("PASS checked operand fetch on hand-built 2/2, 2/4 and 4/4 images")
    return 0


def emit(report, path):
    if path:
        import json

        with open(path, "w") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    sys.exit(main())
