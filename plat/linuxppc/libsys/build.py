from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="linuxppc",
    srcs=(
        sorted_glob("plat/linuxppc/libsys/*.s")
        + sorted_glob("plat/linuxppc/libsys/*.c")
        + [
            f
            for f in sorted_glob("plat/linux/libsys/*.c")
            if not f.endswith("/signal.c")
        ]
        + sorted_glob("plat/linux/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/linuxppc/include"],
)
