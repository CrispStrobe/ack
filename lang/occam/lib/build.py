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
pc_plats = ("pc86",)
bench_plats = ("z80bench",)
v7_plats = ("pdpv7",)
i51_plats = ("mcs51", "stc12", "stc15", "stc89", "stc15w")
# i51: one member per service, so a console program links neither the
# scheduler nor the interprocess channels (adapters/i51hook.h).
i51_adapter = ["./adapters/" + f for f in (
    "i51.c", "i51any.c", "i51open.c", "i51close.c", "i51exit.c",
    "i51hook.c", "i51hook.h", "i51ipc.c", "i51init.e", "i51bmove.e")]
common_sources = [p for p in sorted(glob("lang/occam/lib/*.c"))
                  if p not in ("lang/occam/lib/linux.c", "lang/occam/lib/em.c",
                               "lang/occam/lib/darwin.c")]
for plat in PLATS:
    if plat not in linux_plats + sgtty_plats + darwin_plats + cpm_plats + rpi_plats + dos_plats + pc_plats + bench_plats + v7_plats + i51_plats:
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
               if plat in dos_plats else
               ["./adapters/pc86.c", "./adapters/pc86.s", "plat/pc86/libsys/libsys.h"]
               if plat in pc_plats else
               ["./adapters/z80bench.c", "plat/z80bench/libsys/libsys.h"]
               if plat in bench_plats else
               ["./adapters/pdpv7.c"] if plat in v7_plats else
               i51_adapter if plat in i51_plats else ["./em.c"])
    sources = ([p for p in common_sources if not p.endswith(("/ocrt.c", "/builtin.c"))]
               if plat in i51_plats else common_sources)
    misc = ["./misc.e"] if plat not in i51_plats else []
    ackclibrary(
        name=f"lib_{plat}",
        plat=plat,
        srcs=(sources + adapter
              + misc + ["./par_misc.e", "./unixio.h",
                 "h/ocm_chan.h", "h/ocm_proc.h", "h/ocm_parco.h"]),
        deps=["lang/cem/libcc.ansi/headers"],
    )
    export(
        name=f"all_{plat}",
        items={f"$(PLATIND)/{plat}/liboccam.a": f".+lib_{plat}"},
        deps=["lang/occam/headers+all"],
    )
