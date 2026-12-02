from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="minix68k",
    srcs=(
        sorted_glob("plat/minix68k/libsys/*.s")
        + sorted_glob("plat/minix68k/libsys/*.c")
        + sorted_glob("plat/minix68k/libsys/*.h")
        + sorted_glob("plat/minix/libsys/*.c")
        + sorted_glob("plat/minix/libsys/*.s")
        + sorted_glob("plat/minix/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/minix68k/include"],
)
