from build import PLATS
from build.ab import export
from build.ack import ackclibrary
from glob import glob

# Adapters use each target's actual syscall or EM monitor ABI.
linux_plats = ("linux386", "linux68k", "linuxmips", "linuxppc")
em_plats = ("em22", "em44")
common_sources = [p for p in sorted(glob("lang/occam/lib/*.c"))
                  if p not in ("lang/occam/lib/linux.c", "lang/occam/lib/em.c")]
for plat in PLATS:
    if plat not in linux_plats + em_plats:
        continue
    adapter = (["./linux.c", "plat/linux/libsys/libsys.h", "plat/linux/libsys/syscalls.h"]
               if plat in linux_plats else ["./em.c"])
    ackclibrary(
        name=f"lib_{plat}",
        plat=plat,
        srcs=(common_sources + adapter
              + ["./misc.e", "./par_misc.e", "./unixio.h",
                 "h/ocm_chan.h", "h/ocm_proc.h", "h/ocm_parco.h"]),
        deps=["lang/cem/libcc.ansi/headers"],
    )
    export(
        name=f"all_{plat}",
        items={f"$(PLATIND)/{plat}/liboccam.a": f".+lib_{plat}"},
        deps=["lang/occam/headers+all"],
    )
