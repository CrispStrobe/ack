from build import PLATS
from build.ab import export
from build.ack import ackclibrary
from glob import glob

# Linux channel adapters use each target's kernel ABI.
for plat in PLATS:
    if plat not in ("linux386", "linux68k", "linuxmips", "linuxppc"):
        continue
    ackclibrary(
        name=f"lib_{plat}",
        plat=plat,
        srcs=(sorted(glob("lang/occam/lib/*.c"))
              + ["./misc.e", "./par_misc.e", "./unixio.h",
                 "h/ocm_chan.h", "h/ocm_proc.h",
                 "h/ocm_parco.h", "plat/linux/libsys/libsys.h",
                 "plat/linux/libsys/syscalls.h"]),
        deps=["lang/cem/libcc.ansi/headers"],
    )
    export(
        name=f"all_{plat}",
        items={f"$(PLATIND)/{plat}/liboccam.a": f".+lib_{plat}"},
        deps=["lang/occam/headers+all"],
    )
