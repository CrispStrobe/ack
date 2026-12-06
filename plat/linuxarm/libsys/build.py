from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="linuxarm",
    srcs=(
        sorted_glob("plat/linuxarm/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.c")
        + sorted_glob("plat/linux/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/linuxarm/include"],
)
