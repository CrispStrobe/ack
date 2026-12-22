from build.ack import ackclibrary
from build.archive import sorted_glob

# UART0 console, exit, trap and errno (see each file).
ackclibrary(
    name="libsys",
    plat="atmega328p",
    srcs=sorted_glob("plat/atmega328p/libsys/*.c")
    + sorted_glob("plat/atmega328p/libsys/*.s"),
    deps=["lang/cem/libcc.ansi/headers", "plat/atmega328p/include"],
)
