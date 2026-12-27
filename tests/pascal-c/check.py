#!/usr/bin/env python3
"""Check the fixed Pascal/C/Pascal call boundary on ACK's 4/4 targets."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
SOURCES = ("main.p", "bridge.c", "adjust.p")
# Exact transcripts include the Pascal caller's view of the shared array.
CASES = (
    ("1 3 -10", 0, "3 -70010 -10 99990"),
    ("1 3 10", 0, "3 -69990 10 100010"),
    ("65537 3 5", 1, "-1 -70000 0 100000"),
    ("1 65539 5", 2, "-2 -70000 0 100000"),
    ("1 3 -11", 3, "-3 -70000 0 100000"),
    ("1 3 65537", 3, "-3 -70000 0 100000"),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(stage, target, opt, work, runner):
    work.mkdir()
    ack = stage / "bin/ack"
    env = dict(os.environ, ACKDIR=str(stage), TMPDIR=str(work), LC_ALL="C")
    objects = []
    suffix = ".o"
    if target == "em44":
        suffix = ".k" if opt == "-O0" else ".m"

    def build(platform, *args, refused=None):
        cmd = [ack, "-m" + platform, *args]
        result = subprocess.run(cmd, cwd=work, env=env, input=b"", capture_output=True, timeout=60)
        log = result.stdout + result.stderr
        if refused is None:
            ok = result.returncode == 0
        else:
            ok = result.returncode > 0 and refused in log
        if not ok:
            raise RuntimeError(f"{cmd}: status {result.returncode}, expected {refused!r}: {log!r}")

    for source in SOURCES:
        shutil.copyfile(HERE / source, work / source)
        obj = Path(source).stem + suffix
        build(target, opt, "-c", source)
        objects.append(obj)

    if target == "em44":
        # A 2/2 model must reject the C declarations before a link is possible.
        build("em22", opt, "-c", "-o", "narrow.k", "bridge.c", refused=b"array size is negative")
        if (work / "narrow.k").exists():
            raise ValueError("the EM22 width check left an object")
        print(f"em22 {opt}: rejected the 4/4 bridge")

    # Object-only links need an explicit Pascal startup and runtime.
    build(target, "-.p", "-o", "program", *objects)
    image = work / "program"
    header = image.read_bytes()[:20]
    if target == "em44":
        valid = header[:2] == b"\xad\x0e" and header[6:12] == bytes([3, 0, 4, 0, 4, 0])
    else:
        valid = header[:6] == b"\x7fELF\x01\x01" and header[16:20] == b"\x02\x00\x03\x00"
    if not valid:
        raise ValueError(f"{target} {opt}: wrong program header {header.hex()}")

    refusals = []
    for missing, symbol in zip(objects[1:], ("applyvec", "adjust")):
        other = [obj for obj in objects if obj != missing]
        name = symbol if target == "em44" else "_" + symbol
        build(target, "-.p", "-o", "incomplete", *other, refused=name.encode())
        if (work / "incomplete").exists():
            raise ValueError(f"link without {symbol} left an output")
        refusals.append(symbol)

    runs = []
    for line, status, expected in CASES:
        result = subprocess.run([runner, image], cwd=work, env=env, input=(line + "\n").encode(),
                                capture_output=True, timeout=30)
        actual = result.returncode, result.stdout, result.stderr
        if actual != (status, (expected + "\n").encode(), b""):
            raise ValueError(f"{target} {opt} input {line}: {actual!r}, expected {status}, {expected!r}")
        runs.append(dict(stdin=line, status=status, stdout=result.stdout.decode()))
    print(f"{target} {opt}: 3 objects, 1 link, {len(refusals)} link refusals, {len(runs)} runs")
    return dict(target=target, optimization=opt, objects={o: digest(work / o) for o in objects},
                image=digest(image), missingSymbols=refusals, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=Path(".obj/staging"))
    parser.add_argument("--em-only", action="store_true", help="omit the Linux/i386 target")
    parser.add_argument("--qemu", default="qemu-i386")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    stage = args.staging.resolve()
    runners = {"em44": stage / "lib/ack/em_int"}
    if not args.em_only:
        qemu = shutil.which(args.qemu)
        if not qemu:
            parser.error(f"{args.qemu} is required for Linux/i386")
        runners["linux386"] = Path(qemu).absolute()
    report = dict(sources={s: digest(HERE / s) for s in SOURCES}, driver=digest(stage / "bin/ack"),
                  runners={t: digest(r) for t, r in runners.items()}, builds=[])
    with tempfile.TemporaryDirectory() as tmp:
        for target, runner in runners.items():
            for opt in ("-O0", "-O1"):
                report["builds"].append(check(stage, target, opt, Path(tmp) / (target + opt), runner))
    report["rejectedWidth"] = "em22"
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
