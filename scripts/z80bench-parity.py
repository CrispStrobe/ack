#!/usr/bin/env python3
"""Differential check of ACK z80bench images against SDCC -mz80.

For each fixture in plat/z80bench/tests/parity (C, Pascal, Modula-2, BASIC):

  1. compile with ACK (-mz80bench) and, for C when available, SDCC (-mz80) using
     the same bench memory map as stc-compiler's `z80` target;
  2. run the ACK image on the 8080 runner (plat/z80bench/emu) and on a Z80
     core (the `z80` Python package), and the SDCC image on the Z80 core;
  3. require every port-0 trace to equal the checked-in .expected trace.

Agreement of the two ACK runs checks the runner; agreement of the ACK and
SDCC runs is the parity check. With --emvm, each fixture is also built for
em22 and run on util/emvm (I51-PLAN M2), which must give the same trace. Without SDCC or the `z80` package the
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

COLUMNS = ("ack-8080", "ack-z80", "sdcc-z80", "em22-vm", "stc12-emu8051", "stc15-emu8051",
           "stc12-native", "stc15-native", "stc12-ucsim")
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


def trace_emvm(emvm, image):
    out = subprocess.run([str(emvm), str(image)], input=bytes([INPUT_BYTE]) * 64,
                         capture_output=True, check=False)
    if out.returncode != 0:
        sys.stderr.write(out.stderr.decode(errors="replace"))
        raise RuntimeError(f"emvm exited with {out.returncode}")
    return list(out.stdout)


# Per part: xdata size, EM bytes the VM gets of it, emu8051-stc part id.
PARTS = {
    "stc12": (1024, 768, 0),   # STC12C5A60S2
    "stc15": (1792, 1536, 1),  # STC15F2K60S2
}


def build_stc12_vm(root, image, tmp, part="stc12"):
    """Build util/emvm with SDCC for an STC part around this emvm image.
    Returns the directory holding vm.ihx."""
    xram, memsize, _ = PARTS[part]
    work = tmp / (part + "-" + image.name)
    work.mkdir()
    emvm = root / "util" / "emvm"
    run([sys.executable, str(emvm / "bin2c.py"), str(image), str(work / "image.h")])
    run([sys.executable, str(emvm / "gen_optab.py"), str(root / "etc/ip_spec.t"),
         str(root / "h/em_table"), str(work / "optab.h")])
    flags = ["-mmcs51", "--model-large", "--std-c99", "-DEMCODE=__code",
             "-DEMXDATA=__xdata", f"-DEM_MEMSIZE={memsize}", "-I.", f"-I{emvm}"]
    for src in ("emvm.c", "stc12.c"):
        run(["sdcc", *flags, "-c", str(emvm / src)], cwd=work)
    run(["sdcc", *flags, "--xram-size", str(xram), "--iram-size", "256",
         "--code-size", "61440", "-o", "vm.ihx", "stc12.rel", "emvm.rel"], cwd=work)
    (work / "in.bin").write_bytes(bytes([INPUT_BYTE]) * 64)
    return work


def stc12_result(out, simulator):
    """Split the UART output of util/emvm/stc12.c into trace and status."""
    if not out:
        raise RuntimeError(f"{simulator}: no UART output")
    body, status = list(out[:-1]), out[-1]
    if status == 0xED:
        return "no-mem"
    if status != 0:
        raise RuntimeError(f"{simulator}: run ended with status {status:#04x}")
    return body


def trace_emu8051(runner, work, part="stc12"):
    out = subprocess.run([str(runner), "-p", str(PARTS[part][2]), "vm.ihx"], cwd=work,
                         input=(work / "in.bin").read_bytes(),
                         capture_output=True, timeout=600, check=False)
    if out.returncode != 0:
        raise RuntimeError("emu8051-stc: " + out.stderr.decode(errors="replace"))
    return stc12_result(out.stdout, "emu8051-stc")


def trace_ucsim(ucsim, model, work):
    """Run on ucsim, stopping at a breakpoint on emvm_halt (from the SDCC
    map); ucsim writes its UART output file when it quits."""
    halt = None
    for line in (work / "vm.map").read_text().splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[2] == "_emvm_halt":
            halt = int(fields[1], 16)
    if halt is None:
        raise RuntimeError("no _emvm_halt in vm.map")
    (work / "out.bin").unlink(missing_ok=True)
    subprocess.run([str(ucsim), "-t", model, "-X", "11.0592M",
                    "-S", "in=in.bin,out=out.bin", "vm.ihx"], cwd=work,
                   input=f"break {halt:#x}\nrun\nquit\n".encode(),
                   capture_output=True, timeout=600, check=False)
    out = (work / "out.bin").read_bytes() if (work / "out.bin").exists() else b""
    return stc12_result(out, "ucsim-stc")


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
    parser.add_argument("--emvm", type=Path,
                        help="util/emvm host runner: also run em22 builds (optional)")
    parser.add_argument("--emu8051-run", type=Path,
                        help="scripts/stc12-run/emu8051-run built against "
                             "CrispStrobe/emu8051-stc: run util/emvm built by SDCC for "
                             "the STC12 (needs --emvm and sdcc)")
    parser.add_argument("--ucsim", type=Path,
                        help="ucsim_51 from CrispStrobe/ucsim-stc: the same STC12 "
                             "build on its STC12 model")
    parser.add_argument("--ucsim-model", default="STC12",
                        help="ucsim -t model (default STC12)")
    parser.add_argument("--receipt", type=Path, help="write a JSON receipt here")
    parser.add_argument("--require-all", action="store_true",
                        help="fail instead of skipping when SDCC or the z80 package is missing")
    parser.add_argument("--update", action="store_true", help="rewrite .expected from ACK")
    args = parser.parse_args()
    args.ack = args.ack.resolve()
    args.emu = args.emu.resolve()
    if args.emvm:
        args.emvm = args.emvm.resolve()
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
            if args.emvm:
                em_img = tmp / f"{name}.em22.out"
                run([str(args.ack), "-mem22", "-O", "-o", str(em_img), str(src)], cwd=tmp)
                row["em22ImageSha256"] = sha256(em_img)
                row["em22ImageBytes"] = em_img.stat().st_size
                traces["em22-vm"] = trace_emvm(args.emvm, em_img)
                if args.emu8051_run or args.ucsim:
                    # The 8051 builds use the emvm platform: em22 code with
                    # runtimes sized for 1-2 KB of RAM.
                    vm_img = tmp / f"{name}.emvm.out"
                    run([str(args.ack), "-memvm", "-O", "-o", str(vm_img), str(src)], cwd=tmp)
                    row["emvmImageSha256"] = sha256(vm_img)
                    work = build_stc12_vm(root, vm_img, tmp)
                    if args.emu8051_run:
                        traces["stc12-emu8051"] = trace_emu8051(args.emu8051_run.resolve(), work)
                        work15 = build_stc12_vm(root, vm_img, tmp, "stc15")
                        traces["stc15-emu8051"] = trace_emu8051(args.emu8051_run.resolve(),
                                                                work15, "stc15")
                    if args.emu8051_run:
                        # Native 8051 code from mach/i51 (I51-PLAN M3).
                        for plat, part in (("stc12", "0"), ("stc15", "1")):
                            hexf = tmp / f"{name}.{plat}.ihx"
                            built = subprocess.run([str(args.ack), f"-m{plat}", "-O", "-o",
                                                    str(hexf), str(src)], cwd=tmp,
                                                   capture_output=True, text=True)
                            if built.returncode != 0 and "RAM below the stack" in built.stderr:
                                # aslod -m: the data does not fit; the reset
                                # check would stop it with 0xED
                                traces[f"{plat}-native"] = "no-mem"
                                continue
                            if built.returncode != 0:
                                sys.stderr.write(built.stdout + built.stderr)
                                raise subprocess.CalledProcessError(built.returncode, built.args)
                            out = subprocess.run([str(args.emu8051_run.resolve()), "-p", part,
                                                  str(hexf)],
                                                 input=bytes([INPUT_BYTE]) * 64,
                                                 capture_output=True, timeout=600, check=False)
                            if out.returncode != 0:
                                raise RuntimeError(f"{plat} native: " + out.stderr.decode(errors="replace"))
                            traces[f"{plat}-native"] = stc12_result(out.stdout, f"{plat} native")
                    if args.ucsim:
                        traces["stc12-ucsim"] = trace_ucsim(args.ucsim.resolve(),
                                                            args.ucsim_model, work)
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
            for column in COLUMNS:
                if column not in traces:
                    row[column] = "skipped"
                elif traces[column] == "no-mem":
                    row[column] = "no-mem"
                elif traces[column] == expected:
                    row[column] = "pass"
                else:
                    row[column] = "fail"
                    failed = True
                    got = " ".join(f"{b:02x}" for b in traces[column])
                    print(f"{name} {column}: got {got}", file=sys.stderr)
            results.append(row)
            print(f"{name:12} " + "  ".join(f"{c}={row[c]}" for c in
                                            COLUMNS))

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
