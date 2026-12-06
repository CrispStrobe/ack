from build.ack import ackclibrary
from build.archive import sorted_glob

# The console and the exit call are hand-written for this board: the platform
# is a bare Cortex-M with ARM semihosting as its only I/O (see write.s).
ackclibrary(
    name="libsys",
    plat="mps2-an385",
    srcs=sorted_glob("plat/mps2-an385/libsys/*.s"),
)
