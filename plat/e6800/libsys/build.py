from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="e6800",
    srcs=(
        sorted_glob("plat/e6800/libsys/*.s")
        + sorted_glob("plat/e6800/libsys/*.c")
        + sorted_glob("plat/e6800/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/e6800/include"],
)

