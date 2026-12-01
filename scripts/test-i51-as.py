#!/usr/bin/env python3
"""Check the i51 assembler against sdas8051 (SDCC's 8051 assembler).

Generates one instance of every 8051 instruction form -- all 255 defined
opcodes -- assembles the list with both assemblers, and compares the bytes
instruction by instruction. Also checks that the result covers every
opcode, that out-of-range branches expand as mach/i51/README says, and
that the output survives a round trip through the disassembler of
scripts/i51-debuginfo.py: disassembled and assembled again, it gives the
same bytes.

    test-i51-as.py --as <i51 as> --led <em_led> --aslod <aslod> [--sdas sdas8051]
"""
import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

D, D2, BIT, IMM = "0x45", "0x67", "0x2a", "0x5a"


def forms():
    """(text, label_needed) pairs covering every opcode."""
    out = ["nop", "ret", "reti", "mul ab", "div ab", "da a", "rl a", "rlc a",
           "rr a", "rrc a", "swap a", "inc dptr", "clr a", "cpl a", "clr c",
           "cpl c", "setb c", f"clr {BIT}", f"cpl {BIT}", f"setb {BIT}",
           "jmp @a+dptr", "movc a,@a+dptr", "movc a,@a+pc",
           "movx a,@dptr", "movx @dptr,a", f"mov dptr,#0x1234",
           f"mov c,{BIT}", f"mov {BIT},c", f"push {D}", f"pop {D}",
           f"ljmp 0x1234", f"lcall 0x1234"]
    # AJMP/ACALL carry address bits 10..8 in the opcode: one target per
    # value, all within the first 2 KB page.
    out += [f"{op} 0x{p}23" for op in ("ajmp", "acall") for p in "01234567"]
    for op in ("add", "addc", "subb", "orl", "anl", "xrl"):
        out += [f"{op} a,r{n}" for n in range(8)]
        out += [f"{op} a,{D}", f"{op} a,@r0", f"{op} a,@r1", f"{op} a,#{IMM}"]
    for op in ("orl", "anl", "xrl"):
        out += [f"{op} {D},a", f"{op} {D},#{IMM}"]
    for op in ("orl", "anl"):
        out += [f"{op} c,{BIT}", f"{op} c,/{BIT}"]
    for op in ("inc", "dec"):
        out += [f"{op} a", f"{op} {D}", f"{op} @r0", f"{op} @r1"]
        out += [f"{op} r{n}" for n in range(8)]
    out += [f"mov a,r{n}" for n in range(8)]
    out += [f"mov r{n},a" for n in range(8)]
    out += [f"mov r{n},{D}" for n in range(8)]
    out += [f"mov r{n},#{IMM}" for n in range(8)]
    out += [f"mov {D},r{n}" for n in range(8)]
    out += [f"mov a,{D}", "mov a,@r0", "mov a,@r1", f"mov a,#{IMM}",
            f"mov {D},a", f"mov {D},{D2}", f"mov {D},@r0", f"mov {D},@r1",
            f"mov {D},#{IMM}", "mov @r0,a", "mov @r1,a", f"mov @r0,{D}",
            f"mov @r1,{D}", f"mov @r0,#{IMM}", f"mov @r1,#{IMM}",
            "movx a,@r0", "movx a,@r1", "movx @r0,a", "movx @r1,a",
            f"xch a,{D}", "xch a,@r0", "xch a,@r1", "xchd a,@r0", "xchd a,@r1"]
    out += [f"xch a,r{n}" for n in range(8)]
    # Relative branches to a nearby label (short forms).
    out += ["sjmp L", "jz L", "jnz L", "jc L", "jnc L", f"jb {BIT},L",
            f"jnb {BIT},L", f"jbc {BIT},L", f"cjne a,{D},L", f"cjne a,#{IMM},L",
            f"cjne @r0,#{IMM},L", f"cjne @r1,#{IMM},L", f"djnz {D},L"]
    out += [f"cjne r{n},#{IMM},L" for n in range(8)]
    out += [f"djnz r{n},L" for n in range(8)]
    return out


def ack_bytes(args, lines, tmp):
    src = tmp / "t.s"
    body = [".sect .text", ".sect .rom", ".sect .data", ".sect .bss", ".sect .text"] + [f"L{i}: {l}" if l else "" for i, l in enumerate(lines)]
    src.write_text("\n".join(body) + f"\nL{len(lines)}:\nL:\n")
    run([args.as_, "-o", "t.o", "t.s"], tmp)
    run([args.led, "-b0:0", "-o", "t.out", "t.o"], tmp)
    run([args.aslod, "t.out", "t.bin"], tmp)
    return (tmp / "t.bin").read_bytes()


def sdas_listing(args, lines, tmp):
    """Bytes per line from sdas8051's listing of the same instructions.
    AJMP/ACALL are listed before the linker fills in their 11-bit field,
    so the caller checks those against the Intel encoding instead."""
    src = tmp / "s.asm"
    body = ["\t.area CSEG (ABS,CODE)", "\t.org 0"]
    body += [f"L{i}:\t{l}" for i, l in enumerate(lines)] + [f"L{len(lines)}:", "L:"]
    src.write_text("\n".join(body) + "\n")
    run([args.sdas, "-l", "-o", "s.rel", "s.asm"], tmp)
    per_line = []
    for text in (tmp / "s.lst").read_text().splitlines():
        m = re.match(r"\s*([0-9A-F]{6})\s((?:[0-9A-F]{2}\s)+)\s*\[\s*\d+\]\s+\d+\s+L(\d+):", text + " ")
        if m:
            per_line.append(bytes.fromhex(m.group(2).replace(" ", "")))
    return per_line


def round_trip(args, image, tmp):
    """Disassemble image with i51-debuginfo.py and assemble the text again.
    Every instruction start gets the label L<n>, the names ack_bytes gives
    the source lines, so relative branches come back as the short forms."""
    spec = importlib.util.spec_from_file_location(
        "i51_debuginfo", Path(__file__).with_name("i51-debuginfo.py"))
    dis = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dis)
    starts, pc = [], 0
    while pc < len(image):
        starts.append(pc)
        pc += dis.OPS[image[pc]][1]
    names = {a: f"L{n}" for n, a in enumerate(starts)}
    names[len(image)] = f"L{len(starts)}"
    text = [re.sub(r"\bl(\d+)\b", r"L\1", dis.disasm(image, a, names)[1].lower())
            for a in starts]
    return ack_bytes(args, text, tmp)


def run(cmd, cwd):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(f"failed: {' '.join(map(str, cmd))}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--as", dest="as_", type=Path, required=True)
    p.add_argument("--led", type=Path, required=True)
    p.add_argument("--aslod", type=Path, required=True)
    p.add_argument("--sdas", default=shutil.which("sdas8051"))
    args = p.parse_args()
    args.as_, args.led, args.aslod = (x.resolve() for x in (args.as_, args.led, args.aslod))
    # Each branch targets the next instruction, so no other span-dependent
    # instruction lies between branch and target: ACK's assembler sizes
    # branches conservatively across such clusters (pass-1 label values
    # assume every branch long), which is correct but not what this
    # encoding comparison is about. The far-branch test covers expansion.
    lines = [re.sub(r"\bL$", f"L{i + 1}", l) for i, l in enumerate(forms())]
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ack = ack_bytes(args, lines, tmp)

        # Opcode coverage: first byte of each instruction, from a run that
        # assembles each line alone.
        firsts = set()
        for l in lines:
            single = ack_bytes(args, [re.sub(r"\bL\d*$", "L0", l)], tmp)
            firsts.add(single[0])
        missing = sorted(set(range(256)) - firsts - {0xa5})
        if missing:
            failures.append("opcodes not covered: " + " ".join(f"{m:02x}" for m in missing))

        if args.sdas:
            ref = sdas_listing(args, lines, tmp)
            if len(ref) != len(lines):
                failures.append(f"sdas8051 listing has {len(ref)} lines, expected {len(lines)}")
            pos = 0
            for line, want in zip(lines, ref):
                m = re.match(r"(ajmp|acall) (0x[0-9a-f]+)$", line)
                if m:  # Intel MCS-51: a10 a9 a8 op, then a7..a0
                    addr = int(m.group(2), 16)
                    op = 0x01 if m.group(1) == "ajmp" else 0x11
                    want = bytes([((addr >> 3) & 0xe0) | op, addr & 0xff])
                got = ack[pos:pos + len(want)]
                if got != want:
                    failures.append(f"{line}: i51 {got.hex(' ')} sdas8051 {want.hex(' ')}")
                pos += len(want)
            if pos != len(ack):
                failures.append(f"length differs: i51 {len(ack)} bytes, sdas8051 {pos}")

        again = round_trip(args, ack, tmp)
        if again != ack:
            at = next((i for i, (x, y) in enumerate(zip(ack, again)) if x != y),
                      min(len(ack), len(again)))
            failures.append(f"disassembly round trip differs at byte {at}")

        # Long branches: a target 300 bytes away must expand.
        far = ["jz F", "sjmp F", f"djnz r3,F", f"jb {BIT},F"] + ["nop"] * 300
        b = ack_bytes(args, far + ["F: nop"], tmp)
        # jz: 5 bytes at 0; sjmp: 3 at 5; djnz: 7 at 8; jb: 6 at 15.
        target = 21 + 300
        hi, lo = target >> 8, target & 0xff
        if b[0:5] != bytes([0x70, 0x03, 0x02, hi, lo]):
            failures.append(f"jz far: got {b[0:5].hex(' ')}")
        if b[5:8] != bytes([0x02, hi, lo]):
            failures.append(f"sjmp far: got {b[5:8].hex(' ')}")
        if b[8:15] != bytes([0xdb, 0x02, 0x80, 0x03, 0x02, hi, lo]):
            failures.append(f"djnz far: got {b[8:15].hex(' ')}")
        if b[15:21] != bytes([0x30, int(BIT, 16), 0x03, 0x02, hi, lo]):
            failures.append(f"jb far: got {b[15:21].hex(' ')}")

    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print(f"PASS: {len(lines)} instruction forms, 255 opcodes, far branches expand, "
          "disassembly round trip"
          + ("; byte-identical to sdas8051 (AJMP/ACALL to the Intel encoding)"
             if args.sdas else " (sdas8051 not run)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
