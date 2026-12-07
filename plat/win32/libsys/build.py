from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="win32",
    srcs=(
        sorted_glob("plat/win32/libsys/*.s")
        + sorted_glob("plat/win32/libsys/*.c")
        + sorted_glob("plat/win32/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/win32/include"],
)
