#!/usr/bin/env python3
"""Debug artifacts for an i51 image: listing and address map (I51-PLAN M5.2).

Build with line labels -- -NL makes the C front end emit line numbers,
-Gline makes mach/i51/be turn them into labels -- and link to a.out:

    ack -mstc12 -O -Gline -NL -c.out -o prog.out prog.c

then

    i51-debuginfo.py --staging <ack prefix> --image prog.out --source prog.c \\
                     --listing listing.json --map debug.json

listing.json is the {asm, lineMap, format, v} artifact the SDCC route
already gives debuggers (format "ack"): asm is a disassembly of the code
with the source lines interleaved, lineMap one {addr, file, line} per
instruction. debug.json maps every source line, code symbol and data
symbol to its address -- the input stc-compiler's symbol table builder
needs to describe an ACK build as it describes an SDCC one from the .cdb
-- and says where each procedure with a frame keeps its locals: in its
static blocks in xram and iram, with their addresses and sizes, or in its
EM frame ("frame": true; mach/i51/README, section 4).

-NL changes the image (line numbers limit the optimiser), and -Gline adds no
code to it: like SDCC's --debug, a map is only valid for the image it was
built with. -NL also keeps the source file's name, as given on the
command line, in the data segment (xdata): on the 256-byte parts compile
with a short relative path.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = 1

# ----------------------------------------------------------- 8051 opcodes
# mnemonic templates; operands: d direct, b bit, i #data, I #data16,
# r rel, a addr11, A addr16. "@R" and "R" are filled in from the opcode.


def _table():
    t = {}

    def add(op, text, size):
        t[op] = (text, size)

    for hi, (mn, imm) in {0x20: ("ADD", 1), 0x30: ("ADDC", 1), 0x40: ("ORL", 1),
                          0x50: ("ANL", 1), 0x60: ("XRL", 1), 0x90: ("SUBB", 1)}.items():
        add(hi + 4, f"{mn} A,#i", 2)
        add(hi + 5, f"{mn} A,d", 2)
        add(hi + 6, f"{mn} A,@R0", 1)
        add(hi + 7, f"{mn} A,@R1", 1)
        for n in range(8):
            add(hi + 8 + n, f"{mn} A,R{n}", 1)
    for hi, mn in {0x40: "ORL", 0x50: "ANL", 0x60: "XRL"}.items():
        add(hi + 2, f"{mn} d,A", 2)
        add(hi + 3, f"{mn} d,#i", 3)
    for k in range(8):
        add(0x01 + 0x20 * k, "AJMP a", 2)
        add(0x11 + 0x20 * k, "ACALL a", 2)
    for op, text, size in [
        (0x00, "NOP", 1), (0x02, "LJMP A", 3), (0x03, "RR A", 1), (0x04, "INC A", 1),
        (0x05, "INC d", 2), (0x06, "INC @R0", 1), (0x07, "INC @R1", 1),
        (0x10, "JBC b,r", 3), (0x12, "LCALL A", 3), (0x13, "RRC A", 1), (0x14, "DEC A", 1),
        (0x15, "DEC d", 2), (0x16, "DEC @R0", 1), (0x17, "DEC @R1", 1),
        (0x20, "JB b,r", 3), (0x22, "RET", 1), (0x23, "RL A", 1),
        (0x30, "JNB b,r", 3), (0x32, "RETI", 1), (0x33, "RLC A", 1),
        (0x40, "JC r", 2), (0x50, "JNC r", 2), (0x60, "JZ r", 2), (0x70, "JNZ r", 2),
        (0x72, "ORL C,b", 2), (0x73, "JMP @A+DPTR", 1), (0x74, "MOV A,#i", 2),
        (0x75, "MOV d,#i", 3), (0x76, "MOV @R0,#i", 2), (0x77, "MOV @R1,#i", 2),
        (0x80, "SJMP r", 2), (0x82, "ANL C,b", 2), (0x83, "MOVC A,@A+PC", 1),
        (0x84, "DIV AB", 1), (0x85, "MOV D2,D1", 3), (0x86, "MOV d,@R0", 2),
        (0x87, "MOV d,@R1", 2), (0x90, "MOV DPTR,#I", 3), (0x92, "MOV b,C", 2),
        (0x93, "MOVC A,@A+DPTR", 1), (0xA0, "ORL C,/b", 2), (0xA2, "MOV C,b", 2),
        (0xA3, "INC DPTR", 1), (0xA4, "MUL AB", 1), (0xA5, "DB 0A5H", 1),
        (0xA6, "MOV @R0,d", 2), (0xA7, "MOV @R1,d", 2), (0xB0, "ANL C,/b", 2),
        (0xB2, "CPL b", 2), (0xB3, "CPL C", 1), (0xB4, "CJNE A,#i,r", 3),
        (0xB5, "CJNE A,d,r", 3), (0xB6, "CJNE @R0,#i,r", 3), (0xB7, "CJNE @R1,#i,r", 3),
        (0xC0, "PUSH d", 2), (0xC2, "CLR b", 2), (0xC3, "CLR C", 1), (0xC4, "SWAP A", 1),
        (0xC5, "XCH A,d", 2), (0xC6, "XCH A,@R0", 1), (0xC7, "XCH A,@R1", 1),
        (0xD0, "POP d", 2), (0xD2, "SETB b", 2), (0xD3, "SETB C", 1), (0xD4, "DA A", 1),
        (0xD5, "DJNZ d,r", 3), (0xD6, "XCHD A,@R0", 1), (0xD7, "XCHD A,@R1", 1),
        (0xE0, "MOVX A,@DPTR", 1), (0xE2, "MOVX A,@R0", 1), (0xE3, "MOVX A,@R1", 1),
        (0xE4, "CLR A", 1), (0xE5, "MOV A,d", 2), (0xE6, "MOV A,@R0", 1),
        (0xE7, "MOV A,@R1", 1), (0xF0, "MOVX @DPTR,A", 1), (0xF2, "MOVX @R0,A", 1),
        (0xF3, "MOVX @R1,A", 1), (0xF4, "CPL A", 1), (0xF5, "MOV d,A", 2),
        (0xF6, "MOV @R0,A", 1), (0xF7, "MOV @R1,A", 1),
    ]:
        add(op, text, size)
    for n in range(8):
        add(0x08 + n, f"INC R{n}", 1)
        add(0x18 + n, f"DEC R{n}", 1)
        add(0x78 + n, f"MOV R{n},#i", 2)
        add(0x88 + n, f"MOV d,R{n}", 2)
        add(0xA8 + n, f"MOV R{n},d", 2)
        add(0xB8 + n, f"CJNE R{n},#i,r", 3)
        add(0xC8 + n, f"XCH A,R{n}", 1)
        add(0xD8 + n, f"DJNZ R{n},r", 2)
        add(0xE8 + n, f"MOV A,R{n}", 1)
        add(0xF8 + n, f"MOV R{n},A", 1)
    assert len(t) == 256, len(t)
    return t


OPS = _table()


def disasm(code, pc, names):
    """One instruction at pc -> (size, text)."""
    op = code[pc]
    text, size = OPS[op]
    ops = list(code[pc + 1:pc + size]) + [0, 0]
    nxt = pc + size

    def name(addr):
        return names.get(addr, f"0x{addr:04X}")

    out = text
    k = 0  # index of the next operand byte
    if "D2,D1" in out:  # MOV dir,dir: source byte first
        return size, f"MOV 0x{ops[1]:02X},0x{ops[0]:02X}"
    for token in re.findall(r"#I|#i|\bd\b|\bb\b|\br\b|\ba\b|\bA\b(?!,|\+)", text):
        if token == "#I":
            out = out.replace("#I", f"#0x{ops[k] << 8 | ops[k + 1]:04X}", 1)
            k += 2
        elif token == "#i":
            out = out.replace("#i", f"#0x{ops[k]:02X}", 1)
            k += 1
        elif token == "d":
            out = re.sub(r"\bd\b", f"0x{ops[k]:02X}", out, count=1)
            k += 1
        elif token == "b":
            out = re.sub(r"\bb\b", f"0x{ops[k]:02X}", out, count=1)
            k += 1
        elif token == "r":
            rel = ops[k] - 256 if ops[k] >= 128 else ops[k]
            out = re.sub(r"\br\b", name((nxt + rel) & 0xFFFF), out, count=1)
            k += 1
        elif token == "a":
            out = re.sub(r"\ba\b", name((nxt & 0xF800) | ((op & 0xE0) << 3) | ops[k]), out, count=1)
            k += 1
        elif token == "A" and text.split()[0] in ("LJMP", "LCALL"):
            out = out[:-1] + name(ops[k] << 8 | ops[k + 1])
            k += 2
    return size, out


# ----------------------------------------------------------- the image

def symbols(anm, image):
    """[(addr, section, name)] from the image's symbol table."""
    out = []
    r = subprocess.run([str(anm), str(image)], capture_output=True, text=True, check=True)
    for line in r.stdout.splitlines():
        f = line.split()
        if len(f) >= 4 and f[3] != "(NULL)" and re.fullmatch(r"[0-9a-fA-F]+", f[0]):
            out.append((int(f[0], 16), f[1], f[3]))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--staging", type=Path, required=True, help="ack prefix (bin/anm, bin/aslod)")
    p.add_argument("--image", type=Path, required=True, help="the linked a.out (ack -c.out)")
    p.add_argument("--source", type=Path, required=True, help="the main C source")
    p.add_argument("--listing", type=Path)
    p.add_argument("--map", type=Path)
    args = p.parse_args()
    anm, aslod = args.staging / "bin/anm", args.staging / "bin/aslod"

    syms = symbols(anm, args.image)
    with tempfile.TemporaryDirectory() as tmp:
        binf = Path(tmp) / "image.bin"
        subprocess.run([str(aslod), "-r", str(args.image), str(binf)], check=True)
        code = binf.read_bytes()
    # The code is section 0; it ends where the first symbol of another
    # section that lies above it begins, or at the end of the image.
    text_syms = [a for a, s, _ in syms if s == "0"]
    other = [a for a, s, _ in syms if s in ("1", "2", "3") and a > max(text_syms, default=0)]
    end = min([len(code)] + [a for a in other if a <= len(code)])

    src_name = args.source.name
    src_lines = args.source.read_text(errors="replace").splitlines()
    lines = {}  # addr -> source line
    for addr, sect, name in syms:
        m = re.fullmatch(r"\.Ll\d+_(\d+)", name)
        if m and sect == "0":
            lines.setdefault(addr, int(m.group(1)))
    if not lines:
        sys.exit("no line labels in the image: build with -Gline -NL")
    names = {}
    for addr, sect, name in syms:
        if sect == "0" and not name.startswith((".Ll", ".I", ".S", ".O")) and addr not in names:
            names[addr] = name

    asm, line_map = [], []
    current = None
    pc = 0
    while pc < end:
        if pc in lines:
            current = lines[pc]
            text = src_lines[current - 1].strip() if 0 < current <= len(src_lines) else ""
            asm.append(f"\t\t\t; {src_name}:{current}: {text}")
        if pc in names:
            asm.append(f"{names[pc]}:")
            if pc not in lines:
                current = None  # another procedure: no source line until a label
        size, text = disasm(code, pc, names)
        size = min(size, end - pc)
        raw = " ".join(f"{b:02X}" for b in code[pc:pc + size])
        asm.append(f"  {pc:04X}  {raw:<9} {text}")
        if current is not None:
            line_map.append({"addr": pc, "file": src_name, "line": current})
        pc += size

    if args.listing:
        args.listing.write_text(json.dumps(
            {"asm": "\n".join(asm) + "\n", "lineMap": line_map, "format": "ack", "v": VERSION},
            indent=1) + "\n")
    if args.map:
        code_syms = {n: a for a, s, n in syms if s == "0" and re.fullmatch(r"_\w+", n)}
        # sections 2 and 3: EM data in xdata; 5 and 6: variables mach/i51/be
        # placed in internal RAM (.idata, .ibss: mach/i51/README, section 2)
        space = {"2": "xram", "3": "xram", "5": "iram", "6": "iram"}
        data_syms = {n: {"space": space[s], "addr": a} for a, s, n in syms
                     if s in space and re.fullmatch(r"_\w+", n)}
        # Where each procedure with a frame keeps its locals and arguments
        # (mach/i51/README, section 4): at fixed addresses if the linker kept
        # its static variant -- the xdata block .Ox_<p> and the idata block
        # .Oi_<p>, their sizes .OX_<p> and .OI_<p> -- else in its EM frame.
        named = {n: a for a, s, n in syms if n.startswith((".Ox_", ".Oi_", ".OX_", ".OI_"))}
        local_syms = {}
        # Light procedures keep locals in idata pool slots, saving the
        # caller's slots on the hardware stack instead of building a frame.
        for _, _, n in syms:
            if n.startswith(".OL_"):
                local_syms["_" + n[4:]] = {"registerPool": True}
        # .OD_ marks frame-only procedures. .OF_ marks the frame variant
        # of an overlay candidate whose static variant may have been removed.
        for p in sorted({n[4:] for a, s, n in syms if n.startswith((".OS_", ".OF_", ".OD_"))}):
            blocks = {sp: {"addr": named[f".O{k}_{p}"], "size": named.get(f".O{k.upper()}_{p}", 0)}
                      for k, sp in (("x", "xram"), ("i", "iram")) if f".O{k}_{p}" in named}
            local_syms["_" + p] = blocks or {"frame": True}
        args.map.write_text(json.dumps({
            "format": "ack-i51", "v": VERSION, "source": src_name,
            "lines": [{"addr": a, "file": src_name, "line": l} for a, l in sorted(lines.items())],
            "code": code_syms, "data": data_syms, "locals": local_syms,
        }, indent=1, sort_keys=True) + "\n")
    print(f"{len(lines)} source lines, {len(line_map)} instructions mapped, "
          f"code 0x0000..0x{end:04X}")


if __name__ == "__main__":
    main()
