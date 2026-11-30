from build import PLATS
from build.ab import simplerule
from build.ack import ackclibrary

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

# The i51 runtime (mach/i51/README); one library per platform.
for plat in PLATS:
    ackclibrary(
        name=f"lib_{plat}",
        srcs=isr_defaults
        + [
            "./arith2.s",
            "./arith4.s",
            "./case.s",
            "./code.s",
            "./hwstack.s",
            "./cmp.s",
            "./conv.s",
            "./copy.s",
            "./frame.s",
            "./mon.s",
            "./stack.s",
            "./start.s",
            "./sets.s",
            "./trap.s",
            "./i51.h",
        ],
        plat=plat,
    )
