from build import PLATS
from build.ab import export
from build.ack import ackclibrary
from glob import glob

# Adapters use each target's actual syscall or EM monitor ABI.
linux_plats = ("linux386", "linux68k", "linuxmips", "linuxppc")
em_plats = ("em22", "em24", "em44", "emvm")
sgtty_plats = em_plats + ("minix68k",)
darwin_plats = ("osx386", "osxppc")
cpm_plats = ("cpm",)
rpi_plats = ("rpi",)
dos_plats = ("msdos86", "msdos386")
common_sources = [p for p in sorted(glob("lang/occam/lib/*.c"))
                  if p not in ("lang/occam/lib/linux.c", "lang/occam/lib/em.c",
                               "lang/occam/lib/darwin.c")]
for plat in PLATS:
    if plat not in linux_plats + sgtty_plats + darwin_plats + cpm_plats + rpi_plats + dos_plats:
        continue
    adapter = (["./linux.c", "plat/linux/libsys/libsys.h", "plat/linux/libsys/syscalls.h"]
               if plat in linux_plats else
               ["./darwin.c"] if plat in darwin_plats else
               ["./adapters/cpm.c", "plat/cpm/libsys/cpmsys.h"]
               if plat in cpm_plats else
               ["./adapters/rpi.c", "plat/rpi/libsys/libsys.h"]
               if plat in rpi_plats else
               ["./adapters/dos.c", "./adapters/dos.h",
                "./adapters/dos" + ("86" if plat == "msdos86" else "386") + ".s",
                "plat/msdos/libsys/libsys.h"]
               if plat in dos_plats else ["./em.c"])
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
