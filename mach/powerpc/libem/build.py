from build import PLATS
from build.ack import ackclibrary
from build.archive import sorted_glob

for plat in PLATS:
    ackclibrary(
        name=f"lib_{plat}",
        srcs=sorted_glob("mach/powerpc/libem/*.s"),
        plat=plat,
    )
