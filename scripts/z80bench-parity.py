#!/usr/bin/env python3
"""Differential check of ACK z80bench images against SDCC -mz80.

For each fixture in plat/z80bench/tests/parity (C, Pascal, Modula-2, BASIC):

  1. compile with ACK (-mz80bench) and, for C when available, SDCC (-mz80) using
     the same bench memory map as stc-compiler's `z80` target;
  2. run the ACK image on the 8080 runner (plat/z80bench/emu) and on a Z80
     core (the `z80` Python package), and the SDCC image on the Z80 core;
  3. require every port-0 trace to equal the checked-in .expected trace.

Agreement of the two ACK runs checks the runner; agreement of the ACK and
SDCC runs is the parity check. Without SDCC or the `z80` package the
corresponding columns are reported as skipped, never as passed.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROM_SIZE = 0x8000
INPUT_BYTE = 0x5A
TICK_BUDGET = 400_000_000


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(cmd, **kwargs):
    result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        sys.stderr.write(result.stdout + result.stderr)
        raise subprocess.CalledProcessError(result.returncode, cmd)
    return result


def ihx_to_rom(ihx):
    rom = bytearray(ROM_SIZE)
    for line in Path(ihx).read_text().splitlines():
        if not line.startswith(":"):
            continue
        record = bytes.fromhex(line[1:])
        count, addr, kind = record[0], int.from_bytes(record[1:3], "big"), record[3]
        if kind == 0:
            if addr + count > ROM_SIZE:
                raise ValueError(f"{ihx}: data at {addr:#06x} is outside the ROM")
            rom[addr:addr + count] = record[4:4 + count]
    return bytes(rom)


def trace_8080(emu, image):
    out = run([str(emu), "-t", "-i", hex(INPUT_BYTE), str(image)]).stdout
    return [int(line.split()[2], 16) for line in out.splitlines()
            if line.startswith("OUT 00 ")]


def trace_z80(image):
    import z80

    machine = z80.Z80Machine()
    machine.set_memory_block(0, bytes(image)[:ROM_SIZE])
    trace = []
    rom_writes = []

    def on_output(addr, value):
        if addr & 0xFF == 0:
            trace.append(value)

    def on_write(addr, value):
        if addr < ROM_SIZE:
            rom_writes.append(addr)

    machine.set_output_callback(on_output)
    machine.set_input_callback(lambda addr: INPUT_BYTE if addr & 0xFF == 0 else 0xFF)
    spent = 0
    while not machine.halted:
        if spent >= TICK_BUDGET:
            raise RuntimeError("tick budget exhausted before HALT")
        machine.ticks_to_stop = 1_000_000
        machine.run()
        spent += 1_000_000
    return trace


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path, required=True, help="staged bin/ack")
    parser.add_argument("--emu", type=Path, required=True, help="z80bench 8080 runner")
    parser.add_argument("--sdcc", default=shutil.which("sdcc"), help="sdcc binary (optional)")
    parser.add_argument("--receipt", type=Path, help="write a JSON receipt here")
    parser.add_argument("--require-all", action="store_true",
                        help="fail instead of skipping when SDCC or the z80 package is missing")
    parser.add_argument("--update", action="store_true", help="rewrite .expected from ACK")
    args = parser.parse_args()
    args.ack = args.ack.resolve()
    args.emu = args.emu.resolve()
    # A staged (not installed) ack finds its libraries through ACKDIR.
    os.environ["ACKDIR"] = str(args.ack.parent.parent)

    try:
        import z80  # noqa: F401
        have_z80 = True
    except ImportError:
        have_z80 = False

    if args.require_all and not (have_z80 and args.sdcc):
        parser.error("--require-all: need both the z80 package and sdcc")

    fixtures = sorted(p for p in (root / "plat/z80bench/tests/parity").iterdir()
                      if p.suffix in (".c", ".p", ".mod", ".bas"))
    results = []
    failed = False
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for src in fixtures:
            name = src.name
            row = {"fixture": name, "sourceSha256": sha256(src)}
            ack_bin = tmp / f"{name}.ack.bin"
            run([str(args.ack), "-mz80bench", "-O", "-o", str(ack_bin), str(src)], cwd=tmp)
            row["ackImageSha256"] = sha256(ack_bin)
            row["ackImageBytes"] = ack_bin.stat().st_size
            traces = {"ack-8080": trace_8080(args.emu, ack_bin)}
            if have_z80:
                traces["ack-z80"] = trace_z80(ack_bin.read_bytes())
            if src.suffix == ".c" and args.sdcc and have_z80:
                ihx = tmp / f"{src.stem}.ihx"
                run([args.sdcc, "-mz80", "--std-c99", "--code-loc", "0x0200",
                     "--data-loc", "0x8000", "-o", str(ihx), str(src)], cwd=tmp)
                rom = ihx_to_rom(ihx)
                row["sdccImageSha256"] = hashlib.sha256(rom).hexdigest()
                traces["sdcc-z80"] = trace_z80(rom)

            expected_path = src.with_name(src.name + ".expected")
            if args.update:
                expected_path.write_text(" ".join(f"{b:02x}" for b in traces["ack-8080"]) + "\n")
            expected = [int(x, 16) for x in expected_path.read_text().split()]
            row["traceBytes"] = len(expected)
            for column in ("ack-8080", "ack-z80", "sdcc-z80"):
                if column not in traces:
                    row[column] = "skipped"
                elif traces[column] == expected:
                    row[column] = "pass"
                else:
                    row[column] = "fail"
                    failed = True
                    got = " ".join(f"{b:02x}" for b in traces[column])
                    print(f"{name} {column}: got {got}", file=sys.stderr)
            results.append(row)
            print(f"{name:12} " + "  ".join(f"{c}={row[c]}" for c in
                                            ("ack-8080", "ack-z80", "sdcc-z80")))

    if args.receipt:
        sdcc_version = None
        if args.sdcc:
            sdcc_version = run([args.sdcc, "-v"]).stdout.splitlines()[0]
        revision = run(["git", "rev-parse", "HEAD"], cwd=root).stdout.strip()
        dirty = bool(run(["git", "status", "--porcelain"], cwd=root).stdout.strip())
        args.receipt.write_text(json.dumps({
            "schemaVersion": 1,
            "revision": revision,
            "dirty": dirty,
            "sdcc": sdcc_version,
            "z80Core": "z80 (PyPI)" if have_z80 else None,
            "inputByte": INPUT_BYTE,
            "results": results,
            "passed": not failed,
        }, indent=2) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
