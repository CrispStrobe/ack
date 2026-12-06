from build.ack import ackclibrary
from build.archive import sorted_glob

# The Linux/m68k syscall ABI and the platform-independent Linux stubs are
# shared with linux68k; the 68000 executes the same trap #0 sequence.
ackclibrary(
    name="libsys",
    plat="linux68000",
    srcs=(
        sorted_glob("plat/linux68000/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.c")
        + sorted_glob("plat/linux/libsys/*.s")
        + sorted_glob("plat/linux/libsys/*.h")
    ),
    deps=["lang/cem/libcc.ansi/headers", "plat/linux68000/include"],
)
