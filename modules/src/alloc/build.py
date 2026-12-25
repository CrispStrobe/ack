from build.c import clibrary
from mach.strict import strict

clibrary(
    name="alloc",
    srcs=[
        "./st_alloc.c",
        "./std_alloc.c",
    ],
    hdrs={"alloc.h": "./alloc.h"},
    deps={
        "modules/h",
        "modules/src/system",
    },
    cflags=strict("-Wno-unused-parameter"),
)
