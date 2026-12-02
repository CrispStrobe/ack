from build.ack import ackclibrary
from build.c import clibrary
from build.archive import sorted_glob

clibrary(name="headers", hdrs={"libsysasm.h": "./libsysasm.h"})

ackclibrary(
    name="libsys",
    plat="msdos386",
    srcs=(
        sorted_glob("plat/msdos386/libsys/*.s")
        + sorted_glob("plat/msdos386/libsys/*.c")
        + sorted_glob("plat/msdos386/libsys/*.h")
        + sorted_glob("plat/msdos/libsys/*.c")
        + sorted_glob("plat/msdos/libsys/*.s")
        + sorted_glob("plat/msdos/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/msdos386/include"],
)
