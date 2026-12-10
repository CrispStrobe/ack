from build import PLATS
from build.ab import simplerule, export
from build.ack import ackclibrary, ackcfile
from util.cmisc.build import tabgen

for plat in PLATS:
    lib = ackclibrary(
        name=f"lib_{plat}",
        plat=plat,
        srcs=[
            "./abs.c",
            "./asc.c",
            "./asrt.c",
            "./atn.c",
            "./bc_io.h",
            "./change.c",
            "./close.c",
            "./chr.c",
            "./conversion.c",
            "./dimarr.c",
            "./error.c",
            "./exp.c",
            "./fef.e",
            "./fif.e",
            "./file.c",
            "./hlt.c",
            "./in.c",
            "./inkey.c",
            "./io.c",
            "./lib.h",
            "./log.c",
            "./mki.c",
            "./opnchn.c",
            "./oct.c",
            "./peek.c",
            "./power.c",
            "./prfnum.c",
            "./print.c",
            "./random.c",
            "./read.c",
            "./return.c",
            "./salloc.c",
            "./setline.e",
            "./sgn.c",
            "./sin.c",
            "./sqt.c",
            "./stop.c",
            "./string.c",
            "./swap.c",
            "./tab.c",
            "./time.c",
            "./trace.c",
            "./trap.c",
            "./trpset.c",
            "./write.c",
            "./zone.c",
        ],
        deps=["lang/cem/libcc.ansi/headers", "h"],
    )

    export(
        name=f"all_{plat}",
        items={
            f"$(PLATIND)/{plat}/libbasic.a": f".+lib_{plat}",
        },
    )
