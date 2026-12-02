from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="linux68k",
    srcs=(
        sorted_glob("plat/linux68k/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.c")
        + sorted_glob("plat/linux/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/linux68k/include"],
)
