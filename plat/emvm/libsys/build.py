from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="emvm",
    srcs=(
        sorted_glob("plat/em/libsys/*.c")
        + sorted_glob("plat/em/libsys/*.e")
        + sorted_glob("plat/em/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/emvm/include", "h"],
)
