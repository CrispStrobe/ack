from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="osxppc",
    srcs=(
        sorted_glob("plat/osxppc/libsys/*.s")
        + sorted_glob("plat/osx/libsys/*.c")
        + sorted_glob("plat/osx/libsys/*.s")
        + sorted_glob("plat/osx/libsys/*.h")
        + ["plat/linux/libsys/_hol0.s"]
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/osxppc/include"],
)
