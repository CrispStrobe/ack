from build import PLATS
from build.ab import export
from build.ack import ackclibrary
from glob import glob

sources = sorted(glob("lang/fortran/lib/libF77/*.c")) + sorted(glob("lang/fortran/lib/libI77/*.c"))
sources = [s for s in sources if not s.endswith("/Version.c")]
headers = sorted(glob("lang/fortran/lib/libI77/*.h")) + ["lang/fortran/comp/f2c.h"]

for plat in PLATS:
    ackclibrary(
        name=f"lib_{plat}",
        plat=plat,
        srcs=sources + headers,
        cflags=["-DNON_UNIX_STDIO", "-DSkip_f2c_Undefs"],
        deps=["lang/cem/libcc.ansi/headers"],
    )
    export(
        name=f"all_{plat}",
        items={f"$(PLATIND)/{plat}/libfortran.a": f".+lib_{plat}"},
    )
