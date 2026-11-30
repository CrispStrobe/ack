from build import PLATS
from build.ab import export
from build.ack import ackclibrary
from glob import glob

sources = sorted(glob("lang/fortran/lib/libF77/*.c")) + sorted(glob("lang/fortran/lib/libI77/*.c"))
sources = [s for s in sources if not s.endswith("/Version.c")]
headers = sorted(glob("lang/fortran/lib/libI77/*.h")) + ["lang/fortran/comp/f2c.h"]

stat_platforms = {"linux386", "linux68k", "linuxppc", "linuxmips", "minix68k", "osx386", "osxppc"}
no_unlink_platforms = {"cpm", "osx386", "osxppc", "pc86", "rpi", "z80bench"}
no_signal_platforms = {"mcs51", "stc12", "stc15", "stc15w", "stc89"}

for plat in PLATS:
    flags = ["-DNON_UNIX_STDIO", "-DSkip_f2c_Undefs"]
    if plat not in stat_platforms:
        flags.append("-DF77_NO_STAT")
    if plat in no_unlink_platforms:
        flags.append("-DF77_NO_UNLINK")
    # The i51 monitor implements no OS signals. Its native trap path remains
    # active; there is no Unix signal dispatcher to initialize at startup.
    if plat in no_signal_platforms:
        flags.append("-DF77_NO_SIGNALS")
    ackclibrary(
        name=f"lib_{plat}",
        plat=plat,
        srcs=sources + headers,
        cflags=flags,
        deps=["lang/cem/libcc.ansi/headers"],
    )
    export(
        name=f"all_{plat}",
        items={f"$(PLATIND)/{plat}/libfortran.a": f".+lib_{plat}"},
    )
