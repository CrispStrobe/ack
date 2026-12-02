from build.ack import ackclibrary
from build.archive import sorted_glob

# The EM system library: its mon calls are handled by mach/i51/libem's
# .mon, on the console of boot.s.
ackclibrary(
    name="libsys",
    plat="stc15w",
    srcs=(
        sorted_glob("plat/em/libsys/*.c")
        # write, read and _exit: mach/i51/libem (mon.s), in assembly
        + [f for f in sorted_glob("plat/em/libsys/*.e")
           if f.split("/")[-1] not in ("write.e", "read.e", "_exit.e")]
        + sorted_glob("plat/em/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/stc15w/include", "h"],
)
