#!/usr/bin/env python3
"""Execute the installed Occam i51 profiles with independent UART/status oracles.

Tiny parts run checked integer/array programs. Console and PAR capacity is
measured separately: on a tiny part the console program may be rejected for
its size, or fit and run; a rejected image is never loaded past the flash
limit.
The UART adapter is also executed directly on every CPU model, including its
real RI/SBUF readiness, NUL/255 bytes and RAW/TEXT translation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from brickwright_provenance import staged_inventory

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"mcs51": (2, 65536), "stc12": (0, 61440), "stc15": (1, 61440),
           "stc89": (2, 8192), "stc15w": (3, 8185)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--emu8051-run", type=Path, required=True)
    parser.add_argument("--target", choices=TARGETS, action="append")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    stage, runner, out = (p.resolve() for p in
                          (args.staging, args.emu8051_run, args.output))
    if out.exists():
        parser.error("use a fresh output directory")
    if out.is_relative_to(stage):
        parser.error("output must be outside the installed compiler")
    out.mkdir(parents=True)
    env = os.environ | {"ACKDIR": str(stage)}
    targets = args.target or list(TARGETS)
    sources = ([Path(__file__).resolve(), ROOT / "lib/descr/fe",
                ROOT / "mach/i51/be/ra.h", ROOT / "mach/i51/libem/hwstack.s",
                ROOT / "scripts/stc12-run/emu8051-run.c"]
               + list((ROOT / "lang/occam").rglob("*.c"))
               + list((ROOT / "lang/occam").rglob("*.h"))
               + list((ROOT / "lang/occam").rglob("*.e"))
               + list((ROOT / "lang/occam").rglob("*.ocm"))
               + [ROOT / "lang/occam/comp/occam.g", ROOT / "lang/occam/comp/lex.l"]
               + list((ROOT / "h").glob("ocm_*.h"))
               + list((ROOT / "tests/occam-i51").glob("*"))
               + list((ROOT / "tests/i51").glob("retained-*.e"))
               + [ROOT / "tests/occam" / (n + ".ocm") for n in
                  ("hello", "channels", "alt-input", "bounds", "deadlock", "byte-width")]
               + [ROOT / "plat" / t / "descr" for t in targets])
    identities = {str(p.relative_to(ROOT)): sha(p) for p in sources if p.is_file()}
    inventory = staged_inventory(stage)
    report = {"schemaVersion": 1, "status": "running",
              "scope": "Installed native ACK and real 8051 CPU/UART emulation; named integer profiles and measured console/PAR capacity, no physical-board claim",
              "sourceRevision": subprocess.check_output(
                  ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "sourceSha256": identities, "staging": inventory,
              "runnerSha256": sha(runner), "cases": [], "frontend": []}

    def save():
        (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")

    def command(argv, cwd, data=b"", timeout=60):
        row = {"argv": [str(a) for a in argv], "stdinHex": data.hex()}
        try:
            run = subprocess.run(argv, cwd=cwd, env=env, input=data,
                                 capture_output=True, timeout=timeout)
            row.update(exitCode=run.returncode, timedOut=False,
                       stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
        except subprocess.TimeoutExpired as error:
            row.update(exitCode=None, timedOut=True,
                       stdoutHex=(error.stdout or b"").hex(),
                       stderrHex=(error.stderr or b"").hex())
        return row

    def generated(name, source, old=None, new=None):
        text = source.read_text()
        if old is not None:
            if text.count(old) != 1:
                raise ValueError("negative oracle must replace one exact expression")
            text = text.replace(old, new)
        path = out / name
        path.write_text(text)
        return path

    def check(target, opt, name, source, want, data=b"", extra=(), capacity=False):
        part, limit = TARGETS[target]
        directory = out / (target + "-" + name + "-O" + str(opt))
        directory.mkdir()
        image, aout = directory / "program.ihx", directory / "program.out"
        flags = ["-m" + target, "-O" + str(opt), "-I" + str(ROOT / "h"),
                 "-I" + str(ROOT / "lang/occam/lib")]
        compile_row = command([stage / "bin/ack", *flags, "-o", image,
                               source, *extra], directory)
        row = {"target": target, "optimization": opt, "case": name,
               "source": str(source), "sourceSha256": sha(source),
               "expectedHex": want.hex() if want is not None else None,
               "capacityRejectionAllowed": capacity, "flashLimit": limit,
               "compile": compile_row, "passed": False}
        # The raw linker output is for measurement only, never for bypassing
        # an image rejected by the normal driver/converter.
        linked = command([stage / "bin/ack", *flags, "-c.out", "-o", aout,
                          source, *extra], directory)
        row["symbolCompile"] = linked
        if linked["exitCode"] == 0:
            symbols = command([stage / "bin/anm", aout], directory)
            text = bytes.fromhex(symbols["stdoutHex"]).decode()
            (directory / "symbols.txt").write_text(text)
            names = {fields[3]: int(fields[0], 16) for line in text.splitlines()
                     if len(fields := line.split()) >= 4}
            row.update(staticEndBytes=names["endbss"],
                       mainStackTopBytes=names[".stacktop"],
                       remainingStackBytes=names[".stacktop"] - names["endbss"])
        if compile_row["exitCode"] != 0:
            diagnostic = bytes.fromhex(compile_row["stderrHex"]).decode(errors="replace")
            size = re.search(r"image is (\d+) bytes; the limit is (\d+)", diagnostic)
            row["passed"] = bool(capacity and size and int(size[1]) > limit
                                 and int(size[2]) == limit and not image.exists())
            if size:
                row["imageBytes"] = int(size[1])
        elif want is not None:
            records = [bytes.fromhex(line[1:]) for line in image.read_text().splitlines()]
            if any(len(record) != record[0] + 5 or sum(record) % 256 for record in records):
                raise ValueError("invalid Intel HEX image")
            row.update(imageBytes=sum(record[0] for record in records if record[3] == 0),
                       artifactSha256=sha(image))
            receive = ["-R", "1000000"] if data else []
            ran = command([runner, "-c", "-p", str(part), "-n", "2000000000", *receive, image],
                          directory, data, timeout=90)
            row["run"] = ran
            timing = bytes.fromhex(ran["stderrHex"])
            pattern = (rb"rx " + str(len(data)).encode() + rb" bytes at cycles ([0-9]+)\n"
                       if data else b"") + rb"cycles ([0-9]+)\n"
            match = re.fullmatch(pattern, timing)
            cycles = int(match[2 if data else 1]) if match else None
            valid_timing = bool(match and 0 < cycles < 2000000000)
            if match and data:
                valid_timing = (valid_timing and 1000000 <= int(match[1]) < 1000064
                                and int(match[1]) <= cycles)
            row["timingValidated"] = valid_timing
            if match:
                row["machineCycles"] = cycles
                if data:
                    row["receiveAtCycles"] = int(match[1])
            row["passed"] = (ran["exitCode"] == 0 and not ran["timedOut"]
                             and ran["stdoutHex"] == want.hex() and valid_timing
                             and row["imageBytes"] <= limit)
        report["cases"].append(row)
        print(target, opt, name, "passed" if row["passed"] else "FAILED", flush=True)
        if not row["passed"]:
            print(json.dumps(row), flush=True)
        save()

    save()
    try:
        integers = ROOT / "tests/occam-i51/integers.ocm"
        arrays = ROOT / "tests/occam-i51/arrays.ocm"
        wrong_integer = generated("wrong-integer.ocm", integers, "sum=262150", "sum=262151")
        wrong_array = generated("wrong-array.ocm", arrays, "=120", "=121")
        wrong_device = generated("wrong-device.ocm", ROOT / "tests/occam-i51/no-device.ocm",
                                 "fd=(-19)", "fd=(-20)")
        for target in targets:
            for opt in (0, 1):
                for name, source, want in (
                    ("integers", integers, b"\0"), ("arrays", arrays, b"\0"),
                    ("wrong-integer", wrong_integer, b"\x5b"),
                    ("wrong-array", wrong_array, b"\x5e"),
                    ("wrong-device", wrong_device, b"\x60"),
                    ("no-device", ROOT / "tests/occam-i51/no-device.ocm", b"\0"),
                    ("no-clock", ROOT / "tests/occam-i51/no-clock.ocm", b"NOW\n\x47"),
                    ("invalid-close", ROOT / "tests/occam-i51/invalid-close.ocm", b"CLOSE\n\x48"),
                    ("bounds", ROOT / "tests/occam/bounds.ocm", b"TRAP\n\xe1")):
                    check(target, opt, name, source, want)
                for wrong in (False, True):
                    flags = ["-DWRONG_EXPECTATION=1"] if wrong else []
                    check(target, opt, "retained-argument" + ("-wrong" if wrong else ""),
                          ROOT / "tests/i51/retained-arguments.e", b"\x5b" if wrong else b"\0",
                          extra=[ROOT / "tests/i51/retained-callee.e", *flags])
                    for name, data, expected in (("uart-ready", b"", b"\0"),
                                                 ("uart-bytes", b"\0\xff\r\r", b"\0\xff\r\nT\r\n\0")):
                        check(target, opt, name + ("-wrong" if wrong else ""),
                              ROOT / "tests/occam-i51" / (name + ".c"),
                              b"\x5b" if wrong else expected, data,
                              extra=[ROOT / "lang/occam/lib/adapters/i51.c", *flags])
                tiny = target in ("stc89", "stc15w")
                check(target, opt, "hello", ROOT / "tests/occam/hello.ocm",
                      b"ACK\r\n\0", capacity=tiny)
                if not tiny:
                    check(target, opt, "console", ROOT / "tests/occam-i51/console.ocm",
                          b"\0\xff\r\nT\r\n\0", b"\0\xff\r\r")
                    check(target, opt, "alt-input", ROOT / "tests/occam/alt-input.ocm", b"ready\r\n\0")
                    check(target, opt, "byte-width", ROOT / "tests/occam/byte-width.ocm", b"BYTE\r\n\0")
                    check(target, opt, "deadlock", ROOT / "tests/occam/deadlock.ocm", b"DEADLOCK\n\x49")
                    check(target, opt, "channels", ROOT / "tests/occam/channels.ocm",
                          b"100000\r\nABCD\r\n\0" if target == "mcs51" else b"Heap error\n\x4b")

        # The default host profile remains twenty file channels; only -F3
        # changes the descriptor upper bound. Invalid profile counts fail.
        text = b"var n:\nseq\n    n:=19\n    file[n] ! 'E'\n"
        for flags, bound in (([], 19), (["-F20"], 19), (["-F3"], 2)):
            row = command([stage / "lib/ack/em_occam", "-Vw2p2l4", *flags], out, text)
            compact = out / ("frontend-" + str(len(report["frontend"])) + ".k")
            compact.write_bytes(bytes.fromhex(row["stdoutHex"]))
            decoded = command([stage / "lib/ack/em_decode", compact], out)
            readable = bytes.fromhex(decoded["stdoutHex"]).decode()
            row.update(flags=flags, expectedUpperBound=bound,
                       passed=row["exitCode"] == 0 and decoded["exitCode"] == 0
                       and f" rom 0I2\n rom {bound}I2\n rom 6I2\n" in readable)
            report["frontend"].append(row)
        for flag in ("-F", "-F0", "-F2", "-F21", "-F3x"):
            row = command([stage / "lib/ack/em_occam", flag], out, b"skip\n")
            row.update(flags=[flag], passed=row["exitCode"] not in (0, None)
                       and bool(row["stderrHex"]))
            report["frontend"].append(row)
        if "mcs51" in targets:
            for index in (2, 3):
                source = out / ("file-" + str(index) + ".ocm")
                source.write_text(f"var n:\nseq\n    n:={index}\n    file[n] ! 'E'\n")
                for opt in (0, 1):
                    check("mcs51", opt, "file-" + str(index), source,
                          b"E\0" if index == 2 else b"TRAP\n\xe1")
        report["status"] = "passed" if all(row["passed"] for row in
                                                report["cases"] + report["frontend"]) else "failed"
    finally:
        report["sourceUnchanged"] = all(sha(ROOT / name) == digest for name, digest in identities.items())
        report["stagingUnchanged"] = staged_inventory(stage) == inventory
        if not report["sourceUnchanged"] or not report["stagingUnchanged"]:
            report["status"] = "failed"
        save()
    print(len(report["cases"]), "CPU cells and", len(report["frontend"]), "frontend controls:", report["status"])
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
