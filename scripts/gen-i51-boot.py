#!/usr/bin/env python3
"""Generate an i51 platform's boot.s from its part data (mach/i51/parts).

    gen-i51-boot.py <plat> > plat/<plat>/boot.s

The memory layout per platform is the table below; the interrupt vectors
come from the part data (the datasheet's vector table), mapped to the
handler names of mach/i51/README section 7. A vector whose source cannot
be mapped stops the generator.
"""
import json
import re
import sys
from pathlib import Path

# plat: part data, the part, top of on-chip xdata, interrupt EM stack,
#       minimal main EM stack (checked by aslod -m), vectors used, and the gap
#       the EM stack keeps above the heap (checked at each procedure entry
#       and by brk). The 256-byte parts use a smaller heap gap, but retain
#       32 bytes for interrupt frames independently of main-stack capacity.
PLATS = {
    "stc12": ("stc12c5a60s2", "STC12C5A60S2", "60 KB code, 1 KB of on-chip xdata",
              0x0400, 96, 128, 10, 32),
    "stc15": ("stc15f2k60s2", "STC15F2K60S2", "60 KB code, 1792 bytes of on-chip xdata",
              0x0700, 96, 128, 13, 32),
    "stc89": ("stc89c52rc", "STC89C52RC", "8 KB code, 256 bytes of on-chip xdata, 12T",
              0x0100, 32, 48, 8, 16),
    "stc15w": ("stc15w408as", "STC15W408AS", "8 KB code, 256 bytes of on-chip xdata, no Timer 1",
               0x0100, 32, 48, 13, 16),
    "mcs51": ("mcs51", "generic 8052", "external RAM at 0x0000-0x7FFF, 12T",
              0x8000, 96, 128, 6, 32),
}

# The console UART (UART1), 9600 baud from 11.0592 MHz. Timer 1 in mode 2
# reloading 0xFD on the classic parts; the STC15W408AS has no Timer 1 and
# uses Timer 2 (AUXR: T2R | S1ST2, 12T): 11059200 / 12 / 24 / 4 = 9600.
UART_T1 = ["\tmov SCON,#0x50", "\tmov TMOD,#0x20", "\tmov TH1,#0xfd", "\tsetb TR1"]
UART_T2 = ["\tmov SCON,#0x50", "\tmov T2H,#0xff", "\tmov T2L,#0xe8", "\torl AUXR,#0x11"]
UART = {"stc15w": UART_T2}

# Datasheet vector source -> handler, by keywords (first match wins).
HANDLERS = [
    (r"INT0|External interrupt 0", "isr_int0"),
    (r"INT1|External interrupt 1", "isr_int1"),
    (r"INT2", "isr_int2"),
    (r"INT3", "isr_int3"),
    (r"Timer ?0", "isr_timer0"),
    (r"Timer ?1", "isr_timer1"),
    (r"Timer ?2", "isr_timer2"),
    (r"UART2|S2", "isr_uart2"),
    (r"UART|Serial|S1", "isr_uart"),
    (r"ADC", "isr_adc"),
    (r"LVD", "isr_lvd"),
    (r"PCA|CCP", "isr_pca"),
    (r"SPI", "isr_spi"),
]


# The console routines, which fill the 5 free bytes after each vector but
# the last (linked into every program, they cost no space there): a
# routine continues from one gap to the next with SJMP; what does not fit
# follows the table. Labels go with the next instruction.
def console(plat):
    return (["! The console: UART1 at 9600 baud from 11.0592 MHz.", ".uart:"]
            + UART.get(plat, UART_T1) + ["\tsetb TI", "\tret",
            ".putc:", "\tjnb TI,.putc", "\tclr TI", "\tmov SBUF,a", "\tret",
            "! End of program: the status byte follows the output: the exit",
            "! status; 0xEE after an unhandled trap and 0xED after a stack or",
            "! heap overflow, both preceded by the trap number (.fatal, libem).",
            "! Then the CPU idles in SJMP $.",
            ".exit:", "\tlcall .putc", "1:", "\tjnb TI,1b", ".halt:", "\tsjmp .halt"])


def size(ins):
    op = ins.split()[0]
    if op in ("ret", "reti"):
        return 1
    if op in ("sjmp", "setb", "clr") or ins.endswith(",a"):
        return 2
    return 3  # mov/orl direct,#data, jnb bit,rel, lcall


def final(ins):
    return ins.split()[0] in ("ret", "reti", "sjmp", "ljmp")


def pack(code, ngaps):
    """code (instructions, labels, comments) into ngaps gaps of 5 bytes;
    -> (the gaps' lines, the rest)."""
    items = []  # (lines before, instruction)
    pending = []
    for line in code:
        if line.startswith("\t"):
            items.append((pending, line))
            pending = []
        else:
            pending.append(line)
    gaps = []
    i = 0
    for g in range(ngaps):
        room, lines = 5, []
        while i < len(items):
            pre, ins = items[i]
            n = size(ins)
            # a gap that does not end in a jump or return ends with SJMP
            nxt = size(items[i + 1][1]) if i + 1 < len(items) and final(items[i + 1][1]) else 99
            if not (final(ins) and n <= room) and n + 2 > room and n + nxt > room:
                break
            lines += pre + [ins]
            room -= n
            i += 1
        if lines and not final(lines[-1]):
            lines.append(f"\tsjmp .G{g + 1}")
            if i < len(items):
                items[i] = ([f".G{g + 1}:"] + items[i][0], items[i][1])
        gaps.append(lines)
    rest = [l for pre, ins in items[i:] for l in pre + [ins]]
    return gaps, rest


def handler(source):
    for pattern, name in HANDLERS:
        if re.search(pattern, source, re.I):
            return name
    raise SystemExit(f"no handler name for vector {source!r}")


def main():
    plat = sys.argv[1]
    data_name, part, mem, top, isrstack, minstack, nvec, stkgap = PLATS[plat]
    root = Path(__file__).resolve().parents[1]
    data = json.load(open(root / "mach/i51/parts" / f"{data_name}.json"))
    vectors = sorted(data["vectors"], key=lambda v: v["number"])[:nvec]
    for n, v in enumerate(vectors):
        if v["number"] != n or v["address"] != 3 + 8 * n:
            raise SystemExit(f"unexpected vector {v}")
    # A vector the part lacks (v["present"] false) returns at once.

    L = ["#",
         f"! Startup for the {part} ({mem}). See mach/i51/README.",
         "! Generated by scripts/gen-i51-boot.py from mach/i51/parts; do not edit.",
         "! The startup code itself is mach/i51/libem/start.s; this file gives",
         "! the memory layout, the interrupt vector table and the console, whose",
         "! routines fill the free bytes between the vectors.",
         "!",
         "! EM data is linked into xdata (see descr); its initial contents follow",
         "! the code (aslod -r). The main EM stack grows down from .stacktop; the",
         f"! top {isrstack} bytes, up to .isrtop, are the interrupt handlers' EM stack.",
         "",
         "PSW = 0xd0", "ACC = 0xe0", "DPL = 0x82", "DPH = 0x83",
         "SCON = 0x98", "SBUF = 0x99", "TMOD = 0x89", "TH1 = 0x8d", "TR1 = 0x8e",
         "TI = 0x99",
         "AUXR = 0x8e", "T2H = 0xd6", "T2L = 0xd7", "",
         ".define .stacktop, .isrtop, .minstack, .stkgap, .nullv, .uart",
         ".define .putc, .exit",
         f".isrtop = 0x{top:04x}",
         f".stacktop = .isrtop - {isrstack}",
         f".minstack = {minstack}\t\t! checked at link time (aslod -m)",
         f".stkgap = {stkgap}\t\t! EM stack kept above the heap",
         "",
         ".sect .text", ".sect .rom", ".sect .data", ".sect .bss", ".sect .end",
         ".sect .idata", ".sect .ibss", "",
         ".sect .text",
         "begtext:",
         "\tljmp .start",
         f"! Vectors at 0x0003 + 8 * N, from the datasheet (p. {vectors[0]['page']}).",
         ]
    gaps, rest = pack(console(plat), len(vectors) - 1)
    for n, v in enumerate(vectors):
        if not v.get("present", True):
            L.append(f"\treti\t\t\t! {n}: none on this part ({v['source']})")
            L.append("\t.space 2")
        else:
            L.append(f"\tljmp .vec_{handler(v['source'])}\t! {n}: {v['source']}")
        if n < len(vectors) - 1:
            L += gaps[n]
            used = sum(size(l) for l in gaps[n] if l.startswith("\t"))
            if used < 5:
                L.append(f"\t.space {5 - used}")
    L += ["",
          "! A vector jumps to .vec_<handler>. mach/i51/be emits it, a stub that",
          "! saves the machine (.isave), calls the C function and restores",
          "! (.irestore), with each handler it compiles; mach/i51/libem supplies",
          "! .vec_<handler>: reti for any not defined, so a program without",
          "! handlers links none of that. A handler written in assembly must",
          "! define its .vec_ label itself."]
    L += rest + ["",
          "! Labels at the start of each data section.",
          ".define begtext, begdata, begbss, begidata",
          ".sect .data", "begdata:",
          ".sect .rom", "begrom:",
          ".sect .idata", "begidata:\t\t! (above the static frames' idata: util/led/ovl.c)",
          ".sect .bss", "begbss:",
          ".nullv:\t\t\t! empty argv and envp",
          "\t.space 2", ""]
    sys.stdout.write("\n".join(L))


if __name__ == "__main__":
    main()
