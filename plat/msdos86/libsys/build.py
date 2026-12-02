from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="msdos86",
    srcs=(
        sorted_glob("plat/msdos86/libsys/*.s")
        + sorted_glob("plat/msdos86/libsys/*.c")
        + sorted_glob("plat/msdos86/libsys/*.h")
        + sorted_glob("plat/msdos/libsys/*.c")
        + sorted_glob("plat/msdos/libsys/*.s")
        + sorted_glob("plat/msdos/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/msdos86/include"],
)
