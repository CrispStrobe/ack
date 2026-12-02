from build.ack import ackclibrary
from build.archive import sorted_glob

ackclibrary(
    name="libsys",
    plat="osx386",
    srcs=(
        sorted_glob("plat/osx386/libsys/*.s")
        + sorted_glob("plat/osx/libsys/*.c")
        + sorted_glob("plat/osx/libsys/*.s")
        + sorted_glob("plat/osx/libsys/*.h")
        + ["plat/linux/libsys/_hol0.s", "plat/linux386/libsys/trapno.s"]
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/osx386/include"],
)
