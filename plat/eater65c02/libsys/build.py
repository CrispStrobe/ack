from build.ack import ackclibrary

ackclibrary(
    name="libsys",
    plat="eater65c02",
    srcs=["./head.s", "./console.c", "./signal.c"],
    deps=["lang/cem/libcc.ansi/headers", "plat/eater65c02/include", "h"],
)
