from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="linuxmips",
    srcs=(
        sorted_glob("plat/linuxmips/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.c")
        + sorted_glob("plat/linux/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/linuxmips/include"],
)
