import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

# The 8051 assembler (I51-PLAN M3.2). Built and tested on its own until
# the stc12 platform uses it.
build_as(name="as", arch="i51")

from build.c import cprogram
from mach.strict import strict

# EM -> 8051 assembly (I51-PLAN M3.3).
cprogram(
    name="be",
    cflags=strict("-Wno-unused-parameter"),
    srcs=["./be/be.c", "./be/ra.h", "./be/ovl.h", "./be/fold.h", "./be/case.h",
          "./be/dgc.h"],
    deps=[
        "h",
        "modules/h",
        "modules/src/alloc",
        "modules/src/read_em+lib_kv",
        "modules/src/string",
        "modules/src/system",
        "modules/src/em_data",
    ],
)
