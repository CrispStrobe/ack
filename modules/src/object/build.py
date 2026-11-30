from build.c import clibrary
from glob import glob

clibrary(
    name="object",
    srcs=sorted(glob("modules/src/object/*.c")) + ["./obj.h"],
    deps=["h"],
    hdrs={"object.h": "./object.h"},
)
