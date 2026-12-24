#!/usr/bin/env python3
"""Build every target's test programs and run them on their own emulator.

The matrix is data, not code: one entry per target platform, each naming the
repository files it needs (``requires``), the host programs it needs
(``tools``) and the command that proves that target end to end.  An entry
whose files or tools are absent is reported as SKIP with the reason, so this
file can name targets whose support has not landed yet and start covering
them the moment it does.  A suite that exits 77 or 78 tested nothing and is a
SKIP as well.  A suite that passes but prints `skip:` or `SKIP` lines left some
of its checks out; the row stays a PASS and repeats those lines.  A target
whose command fails is a FAIL, and the exit status is non-zero.

Every command runs with the checkout as working directory and with
``ACKMATRIX_STAGING``, ``ACKMATRIX_OBJ`` and ``ACKMATRIX_PLATFORM`` in the
environment.  Receipts are written as one JSON document per run.
"""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]

# Each entry: name, targets (the -m values it covers), requires (repo paths),
# tools (programs on PATH), cmd (what to run), note.
HOST = {"Linux": "linux", "Darwin": "darwin", "Windows": "windows"}.get(platform.system(), "other")

PLATFORMS = [
    {
        "name": "em22",
        "targets": ["em22"],
        "requires": ["scripts/test-fortran-runtime.py"],
        "cmd": ["python3", "scripts/test-fortran-runtime.py", "--staging", "{staging}",
                "--target", "em22", "--em-int", "{staging}/lib/ack/em_int",
                "--output", "{obj}/target-matrix/em22-fortran"],
        "note": "Fortran runtime interpreted by em_int on the 16-bit EM model",
    },
    {
        "name": "em24",
        "targets": ["em24"],
        "requires": ["scripts/test-a68-runtime.py"],
        "cmd": ["python3", "scripts/test-a68-runtime.py", "--staging", "{staging}",
                "--target", "em24", "--output", "{obj}/target-matrix/em24-a68"],
        "note": "Algol 68 runtime on the 24-bit EM model",
    },
    {
        "name": "em44",
        "targets": ["em44"],
        "requires": ["scripts/test-occam-runtime.py"],
        "cmd": ["python3", "scripts/test-occam-runtime.py", "--staging", "{staging}",
                "--target", "em44", "--output", "{obj}/target-matrix/em44-occam"],
        "note": "Occam runtime interpreted by em_int on the 32-bit EM model",
    },
    {
        "name": "linux386",
        "targets": ["linux386"],
        "requires": ["tests/frontend/check.py"],
        "tools": ["qemu-i386"],
        "cmd": ["python3", "tests/frontend/check.py", "--ack", "{ack}",
                "--platform", "linux386", "--runner", "qemu-i386"],
        "note": "C, Pascal and BASIC frontends, -O0 and -O6, run under qemu-i386",
    },
    {
        "name": "linux68k",
        "targets": ["linux68k"],
        "requires": ["tests/frontend/check.py"],
        "tools": ["qemu-m68k"],
        "cmd": ["python3", "tests/frontend/check.py", "--ack", "{ack}",
                "--platform", "linux68k", "--runner", "qemu-m68k"],
        "note": "C, Pascal and BASIC frontends, -O0 and -O6, run under qemu-m68k",
    },
    {
        "name": "linuxmips",
        "targets": ["linuxmips"],
        "requires": ["tests/mips/check-data-layout.py"],
        "tools": ["qemu-mipsel"],
        "cmd": ["python3", "tests/mips/check-data-layout.py", "--ack", "{ack}",
                "--runner", "qemu-mipsel"],
        "note": "data layout and instruction encodings executed under qemu-mipsel",
    },
    {
        "name": "linuxppc",
        "targets": ["linuxppc"],
        "requires": ["scripts/test-occam-runtime.py"],
        "tools": ["qemu-ppc"],
        "cmd": ["python3", "scripts/test-occam-runtime.py", "--staging", "{staging}",
                "--target", "linuxppc", "--output", "{obj}/target-matrix/linuxppc-occam"],
        "note": "Occam runtime on PowerPC, run under qemu-ppc",
    },
    {
        "name": "linuxarm",
        "targets": ["linuxarm"],
        "requires": ["mach/arm/tests/run.py"],
        "tools": ["qemu-arm"],
        "cmd": ["python3", "mach/arm/tests/run.py", "--ack", "{ack}",
                "--runner", "qemu-arm", "--output", "{obj}/target-matrix/linuxarm"],
        "note": "C, Pascal and Modula-2 images for 32-bit ARM under qemu-arm",
    },
    {
        "name": "linux68000",
        "targets": ["linux68000"],
        "requires": ["scripts/test-linux68000-plat.py"],
        "tools": ["qemu-m68k"],
        "cmd": ["env", "ACKDIR={staging}", "python3", "scripts/test-linux68000-plat.py",
                "--runner", "local", "--sets", "core,m2,bugs"],
        "note": "plain 68000 images under qemu-m68k -cpu m68000",
    },
    {
        "name": "cpm",
        "targets": ["cpm"],
        # The CP/M emulator's BDOS console-status path answers differently on
        # macOS (bdos-input prints "BDOS readiness mismatch" with piped stdin),
        # so this suite is qualified on the Linux host, where CI runs it.
        "hosts": ["linux"],
        "requires": ["scripts/test-occam-cpm.py", "plat/cpm/emu/build.py",
                     "{obj}/plat/cpm/emu/+emu/emu"],
        "cmd": ["python3", "scripts/test-occam-cpm.py", "--staging", "{staging}",
                "--emulator", "{obj}/plat/cpm/emu/+emu/emu",
                "--output", "{obj}/target-matrix/cpm-occam"],
        "note": "8080 CP/M programs executed by ACK's own CP/M emulator",
    },
    {
        "name": "pc86-z80bench",
        "targets": ["pc86", "z80bench"],
        "requires": ["scripts/test-occam-bare-platforms.py",
                     "{obj}/plat/pc86/emu/+emu/emu", "{obj}/plat/z80bench/emu/+emu/emu"],
        "cmd": ["python3", "scripts/test-occam-bare-platforms.py", "--staging", "{staging}",
                "--pc86-emulator", "{obj}/plat/pc86/emu/+emu/emu",
                "--z80bench-emulator", "{obj}/plat/z80bench/emu/+emu/emu",
                "--output", "{obj}/target-matrix/bare-platforms"],
        "note": "PC/XT and Z80 bare-metal images on the emulators ACK builds itself",
    },
    {
        "name": "msdos86",
        "targets": ["msdos86"],
        "requires": ["scripts/test-occam-dos.py", ".obj/dos-test-deps/env.sh"],
        "cmd": ["sh", "-c",
                ". {obj}/dos-test-deps/env.sh && python3 scripts/test-occam-dos.py "
                "--staging {staging} --dosbox \"$ACK_DOSBOX\" --flavor dosbox-x "
                "--cwsdpmi \"$ACK_CWSDPMI\" --output {obj}/target-matrix/dos"],
        "note": "DOS images under DOSBox-X (deps fetched by scripts/fetch-dos-test-deps.py)",
    },
    {
        "name": "win32",
        "targets": ["win32"],
        "requires": ["tests/win32/check.sh", "plat/win32/build.py"],
        "tools": ["wine"],
        "cmd": ["sh", "tests/win32/check.sh", "{staging}", "--wine", "wine"],
        "note": "PE32 console images built by ACK and run under wine",
    },
    {
        "name": "eater65c02",
        "targets": ["eater65c02", "6500"],
        "requires": ["plat/eater65c02/tests/run-tests.sh"],
        "tools": ["node"],
        "cmd": ["sh", "plat/eater65c02/tests/run-tests.sh", "{staging}"],
        "note": "65C02 ROM images in the bw-board 65C02 emulator",
    },
    {
        "name": "z80native",
        "targets": ["z80native", "z80"],
        "requires": ["scripts/z80native-compare.py"],
        "tools": ["python3"],
        "cmd": ["sh", "-c",
                "python3 -c 'import z80' 2>/dev/null || {{ echo 'the z80 Python package is missing'; exit 78; }}; "
                "python3 scripts/z80native-compare.py --ack {ack} "
                "--emu {obj}/plat/z80bench/emu/+emu/emu --python python3"],
        "note": "Z80-backend images on a real Z80 core, compared with the 8080 route",
    },
    {
        "name": "mps2-an385",
        "targets": ["mps2-an385", "thumb"],
        "requires": ["tests/mach-thumb/run-tests.py"],
        "tools": ["arm-none-eabi-as", "qemu-system-arm"],
        "cmd": ["python3", "tests/mach-thumb/run-tests.py", "."],
        "note": "ARMv6-M Thumb images on qemu-system-arm -M mps2-an385",
    },
    {
        "name": "stm32f4",
        "targets": ["stm32f4"],
        "requires": ["tests/stm32f4/run-tests.py", "plat/stm32f4/build.py"],
        "tools": ["qemu-system-arm"],
        "cmd": ["python3", "tests/stm32f4/run-tests.py", "."],
        "note": "STM32F4 bare-metal images on qemu-system-arm -M netduinoplus2",
    },
    {
        "name": "stm32f1",
        "targets": ["stm32f1"],
        "requires": ["tests/stm32f1/run-tests.py", "plat/stm32f1/build.py"],
        "tools": ["qemu-system-arm"],
        "cmd": ["python3", "tests/stm32f1/run-tests.py", "."],
        "note": "STM32F1 bare-metal images on qemu-system-arm -M stm32vldiscovery",
    },
    {
        "name": "stm32f2",
        "targets": ["stm32f2"],
        "requires": ["tests/stm32f2/run-tests.py", "plat/stm32f2/build.py"],
        "tools": ["qemu-system-arm"],
        "cmd": ["python3", "tests/stm32f2/run-tests.py", "."],
        "note": "STM32F2 bare-metal images on qemu-system-arm -M netduino2",
    },
    {
        "name": "microbit1",
        "targets": ["microbit1"],
        "requires": ["tests/microbit1/run-tests.py", "plat/microbit1/build.py"],
        "tools": ["qemu-system-arm"],
        "cmd": ["python3", "tests/microbit1/run-tests.py", "."],
        "note": "micro:bit v1 bare-metal images on qemu-system-arm -M microbit",
    },
    {
        "name": "atmega328p",
        "targets": ["atmega328p", "avr"],
        "requires": ["mach/avr/tests/run.sh", "{obj}/avrjs/node_modules/avr8js/package.json"],
        "tools": ["avr-gcc", "avr-as", "avr-ld", "avr-objcopy", "node"],
        "cmd": ["env", "ACKDIR={staging}", "OBJ={obj}", "AVR8JS_DIR={obj}/avrjs",
                "sh", "mach/avr/tests/run.sh"],
        "note": "AVR images in avr8js",
    },
    {
        "name": "atmega328p-driver-probe",
        "targets": ["atmega328p", "avr"],
        "requires": ["plat/atmega328p/probe-driver.sh",
                     "{obj}/avrjs/node_modules/avr8js/package.json"],
        "tools": ["node"],
        "cmd": ["env", "ACKDIR={staging}", "OBJ={obj}", "AVR8JS_DIR={obj}/avrjs",
                "sh", "plat/atmega328p/probe-driver.sh"],
        "note": "Opt-in ACK driver to Intel HEX and exact UART/exit replay on ATmega328P",
    },
    {
        "name": "atmega328p-sdk",
        "targets": ["atmega328p", "avr"],
        "requires": ["tests/atmega328p/run-sdk.sh",
                     "{staging}/share/ack/atmega328p/libc.a",
                     "{obj}/avrjs/node_modules/avr8js/package.json"],
        "tools": ["node"],
        "cmd": ["env", "ACKDIR={staging}", "AVR8JS_DIR={obj}/avrjs",
                "sh", "tests/atmega328p/run-sdk.sh"],
        "note": "Installed C platform from an extracted SDK; build it with make plat/atmega328p/+all",
    },
    {
        "name": "rp2040",
        "targets": ["rp2040"],
        "requires": ["tests/rp2040/run-tests.py"],
        "tools": ["node"],
        "cmd": ["python3", "tests/rp2040/run-tests.py", "."],
        "note": "RP2040 UF2 images in rp2040js",
    },
]


# Suites skip as a whole with 77 (the automake convention) or 78.
SKIP_STATUSES = (77, 78)
# "skip: reason" (shell suites) or "SKIP check reason" (Python suites).
SKIPPED_CHECK = re.compile(r"^(?:skip:|SKIP ).*$", re.MULTILINE)


def expand(command, mapping):
    """Substitute {name} placeholders, dropping arguments that become empty."""
    expanded = []
    for argument in command:
        try:
            value = argument.format(**mapping)
        except KeyError:
            value = argument
        if value == "":
            continue
        expanded.append(value)
    return expanded


def run(entry, mapping, timeout, verbose):
    command = expand(entry["cmd"], mapping)
    print("+ " + shlex.join(command), flush=True)
    started = time.time()
    try:
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True,
                                timeout=timeout, env=dict(os.environ, **mapping["env"]))
    except subprocess.TimeoutExpired:
        return {"status": "FAIL", "seconds": round(time.time() - started, 1),
                "detail": "timed out after " + str(timeout) + " seconds"}
    seconds = round(time.time() - started, 1)
    if result.stdout and (verbose or result.returncode):
        print(result.stdout.rstrip(), flush=True)
    if result.stderr and (verbose or result.returncode):
        print(result.stderr.rstrip(), file=sys.stderr, flush=True)
    if result.returncode == 0:
        skipped = SKIPPED_CHECK.findall(result.stdout + "\n" + result.stderr)
        if skipped:
            return {"status": "PASS", "seconds": seconds, "skipped_checks": skipped,
                    "detail": skipped}
        return {"status": "PASS", "seconds": seconds}
    if result.returncode in SKIP_STATUSES:
        return {"status": "SKIP", "seconds": seconds,
                "detail": (result.stdout + result.stderr).strip().splitlines()[-1:] or ["exit %d" % result.returncode]}
    return {"status": "FAIL", "seconds": seconds, "exit": result.returncode,
            "detail": (result.stderr or result.stdout).strip().splitlines()[-6:]}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--staging", default=".obj/staging",
                        help="build staging directory (default: .obj/staging)")
    parser.add_argument("--obj", default=".obj", help="build object directory")
    parser.add_argument("--platform", action="append", default=[],
                        help="run only these platforms (repeatable, default: all)")
    parser.add_argument("--timeout", type=int, default=900, help="per platform, seconds")
    parser.add_argument("--receipt", default="", help="write a JSON receipt here")
    parser.add_argument("--list", action="store_true", help="list the platforms and exit")
    parser.add_argument("--verbose", action="store_true", help="show output of passing runs")
    args = parser.parse_args()

    if args.list:
        for entry in PLATFORMS:
            print(entry["name"].ljust(16) + " ".join(entry["targets"]))
        return 0

    staging = str(Path(args.staging).resolve())
    obj = str(Path(args.obj).resolve())
    mapping = {
        # GNU make is gmake on hosts whose own make is the BSD one (macOS).
        "make": shutil.which("gmake") or "make",
        "staging": staging,
        "obj": obj,
        "ack": staging + "/bin/ack",
        "env": {"ACKMATRIX_STAGING": staging, "ACKMATRIX_OBJ": obj},
    }

    # Each suite refuses a stale output directory, so start from a clean one.
    shutil.rmtree(Path(obj) / "target-matrix", ignore_errors=True)

    selected = [entry for entry in PLATFORMS
                if not args.platform or entry["name"] in args.platform]
    unknown = set(args.platform) - {entry["name"] for entry in PLATFORMS}
    if unknown:
        parser.error("unknown platform(s): " + ", ".join(sorted(unknown)))

    rows = []
    for entry in selected:
        mapping["env"]["ACKMATRIX_PLATFORM"] = entry["name"]
        hosts = entry.get("hosts")
        if hosts and HOST not in hosts:
            rows.append({"name": entry["name"], "targets": entry["targets"], "note": entry["note"],
                         "status": "SKIP", "seconds": 0.0,
                         "detail": "qualified on " + ", ".join(hosts) + " only (this host is " + HOST + ")"})
            continue
        missing = []
        for path in entry.get("requires", []):
            try:
                path = path.format(**mapping)
            except KeyError:
                pass
            if not Path(path if os.path.isabs(path) else ROOT / path).exists():
                missing.append(path)
        absent = [tool for tool in entry.get("tools", []) if shutil.which(tool) is None]
        if missing or absent:
            reason = []
            if missing:
                reason.append("not in this tree: " + ", ".join(missing))
            if absent:
                reason.append("missing tool: " + ", ".join(absent))
            result = {"status": "SKIP", "seconds": 0.0, "detail": "; ".join(reason)}
        else:
            result = run(entry, mapping, args.timeout, args.verbose)
        rows.append(dict(result, name=entry["name"], targets=entry["targets"],
                         note=entry["note"]))

    width = max(len(row["name"]) for row in rows) if rows else 10
    print()
    for row in rows:
        line = row["name"].ljust(width) + " " + row["status"].ljust(5)
        if row["seconds"]:
            line += " %5.1fs" % row["seconds"]
        else:
            line += "       "
        if row.get("detail"):
            detail = row["detail"]
            if isinstance(detail, list):
                detail = "; ".join(str(item) for item in detail)
            line += " " + detail
        print(line)

    counts = {status: sum(row["status"] == status for row in rows)
              for status in ("PASS", "FAIL", "SKIP")}
    print("\n%d passed, %d failed, %d skipped" % (counts["PASS"], counts["FAIL"], counts["SKIP"]))

    if args.receipt:
        receipt = {"schema": "ack-target-matrix/1",
                   "staging": staging, "obj": obj, "counts": counts, "platforms": rows}
        path = Path(args.receipt)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(receipt, indent=1) + "\n")
        print("receipt: " + str(path))
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
