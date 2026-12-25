from build.c import clibrary
from mach.strict import strict

clibrary(
    name="string",
    srcs=["./bts2str.c", "./long2str.c"],
    hdrs={"ack_string.h": "./ack_string.h"},
    cflags=strict("-Wno-unused-parameter"),
)
