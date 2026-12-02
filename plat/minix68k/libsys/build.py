from pathlib import Path

from build.ack import ackclibrary
from build.archive import sorted_glob

sources = (
    sorted_glob("plat/minix68k/libsys/*.s")
    + sorted_glob("plat/minix68k/libsys/*.c")
    + sorted_glob("plat/minix68k/libsys/*.h")
    + sorted_glob("plat/minix/libsys/*.c")
    + sorted_glob("plat/minix/libsys/*.s")
    + sorted_glob("plat/minix/libsys/*.h")
)
# execnl also defines execn in both the C implementation and the assembly
# wrapper. Keep one provider so callers using both functions link reliably.
standalone_execn = {"execn.s", "_execn.c"}

ackclibrary(
    name="libsys",
    plat="minix68k",
    srcs=[source for source in sources if Path(source).name not in standalone_execn],
    deps=["lang/cem/libcc.ansi/headers", "plat/minix68k/include"],
)
