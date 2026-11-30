from build import PLATS
from build.ack import ackclibrary

# The i51 runtime (mach/i51/README); one library per platform.
for plat in PLATS:
    ackclibrary(
        name=f"lib_{plat}",
        srcs=[
            "./arith2.s",
            "./arith4.s",
            "./case.s",
            "./cmp.s",
            "./conv.s",
            "./copy.s",
            "./frame.s",
            "./mon.s",
            "./stack.s",
            "./sets.s",
            "./trap.s",
            "./i51.h",
        ],
        plat=plat,
    )
