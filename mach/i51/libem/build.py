from build import PLATS
from build.ab import simplerule
from build.ack import ackclibrary
import subprocess

# Interrupt handlers (mach/i51/README, section 7); the platform's vector
# table calls those its part has.
ISRS = [
    "isr_int0", "isr_timer0", "isr_int1", "isr_timer1", "isr_uart",
    "isr_adc", "isr_lvd", "isr_pca", "isr_uart2", "isr_spi",
    "isr_int2", "isr_int3", "isr_timer2",
]

isr_defaults = [
    simplerule(
        name=f"{isr}",
        ins=["./make_isr.sh"],
        outs=[f"={isr}.s"],
        commands=[f"$[ins[0]] {isr} > $[outs]"],
    )
    for isr in ISRS
]

# The runtime sources, each split into one object per routine
# (./split.py, I51-PLAN M3.9) so that led links only what a program uses.
SOURCES = [
    "arith2", "arith4", "case", "code", "cwin", "float", "hwstack", "cmp", "conv",
    "copy", "frame", "mon", "regarg", "rodata", "stack", "start", "sets", "trap",
    "rndrem",
]


def pieces(stem):
    n = int(subprocess.check_output(
        ["python3", "mach/i51/libem/split.py", "--count", f"mach/i51/libem/{stem}.s"]))
    return simplerule(
        name=f"split_{stem}",
        ins=["./split.py", f"./{stem}.s"],
        outs=[f"={stem}_{i}.s" for i in range(n)],
        commands=[f"$(PYTHON) $[ins[0]] $[ins[1]] $[dir]/{stem}_ {n}"],
    )


split_sources = [pieces(stem) for stem in SOURCES]

# The i51 runtime (mach/i51/README); one library per platform.
for plat in PLATS:
    ackclibrary(
        name=f"lib_{plat}",
        srcs=isr_defaults + split_sources + ["./i51.h"],
        plat=plat,
    )
