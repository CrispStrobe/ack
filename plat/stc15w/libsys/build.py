from build.ack import ackclibrary
from glob import glob

# The EM system library: its mon calls are handled by mach/i51/libem's
# .mon, on the console of boot.s.
ackclibrary(
    name="libsys",
    plat="stc15w",
    srcs=(
        glob("plat/em/libsys/*.c")
        + glob("plat/em/libsys/*.e")
        + glob("plat/em/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/stc15w/include", "h"],
)
