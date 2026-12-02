from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="pdpv7",
    srcs=(
        sorted_glob("plat/pdpv7/libsys/*.s")
        + sorted_glob("plat/pdpv7/libsys/*.c")
        + sorted_glob("plat/pdpv7/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/pdpv7/include"],
)
