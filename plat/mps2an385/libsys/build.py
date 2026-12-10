from build.ack import ackclibrary
from build.archive import sorted_glob

# The console and the exit call are written for this board: the platform is
# a bare Cortex-M with ARM semihosting as its only I/O (see write.c and
# semihost.s).
ackclibrary(
    name="libsys",
    plat="mps2an385",
    srcs=sorted_glob("plat/mps2an385/libsys/*.c")
    + sorted_glob("plat/mps2an385/libsys/*.s"),
    deps=["lang/cem/libcc.ansi/headers", "plat/mps2an385/include"],
)
