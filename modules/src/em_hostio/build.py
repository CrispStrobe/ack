from build.c import hostclibrary
from mach.strict import strict

hostclibrary(
    name="em_hostio",
    srcs=["./hostio.c"],
    hdrs={"em_hostio.h": "./em_hostio.h"},
    deps=["h"],
    cflags=strict("-Wno-unused-parameter"),
)
