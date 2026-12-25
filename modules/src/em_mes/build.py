from build.c import clibrary
from glob import glob
from mach.strict import strict


clibrary(
    name="em_mes",
    srcs=sorted(glob("modules/src/em_mes/*.c")),
    deps=["modules/h", "modules/src/em_code+lib_k"],
    cflags=strict("-Wno-unused-parameter"),
)
