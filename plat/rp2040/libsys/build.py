from build.ack import ackclibrary
from build.archive import sorted_glob

# The console and the exit call are hand-written for this board: the platform
# is a bare Cortex-M0+ whose only output is UART0 (see write.s).
ackclibrary(
    name="libsys",
    plat="rp2040",
    srcs=sorted_glob("plat/rp2040/libsys/*.s")
    + sorted_glob("plat/rp2040/libsys/*.c"),
    # the C sources include <errno.h>, <fcntl.h>, <signal.h> and
    # <unistd.h>: declare them, or a sandboxed build cannot see them
    deps=["lang/cem/libcc.ansi/headers", "plat/rp2040/include"],
)
