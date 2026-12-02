from build.ab import simplerule
from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="rpi",
    srcs=(
        sorted_glob("plat/rpi/libsys/*.c")
        + sorted_glob("plat/rpi/libsys/*.h")
        + sorted_glob("plat/rpi/libsys/*.s")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/rpi/include"],
)
