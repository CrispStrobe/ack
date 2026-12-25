from build.c import clibrary
from mach.strict import strict
from glob import glob

clibrary(
    name="system",
    srcs=sorted(glob("modules/src/system/*.c")),
    hdrs={"system.h": "./system.h"},
    deps=["modules/src/data", "modules/src/string"],
    cflags=strict("-Wno-unused-parameter"),
)
