import importlib

from build.c import cprogram
from mach.proto.mcg.build import build_mcg
from mach.strict import strict

# The assembler (mach/thumb/as). The Thumb-1 encodings depend on the operand
# shapes, so the grammar encodes them by hand instead of from an
# instructions.dat table; see doc/THUMB-FEASIBILITY.md section 9.
build_as = importlib.import_module("mach.proto.as.build").build_as
build_as(name="as", arch="thumb")

build_mcg(
    name="mcg",
    arch="thumb",
    arch_cflags=strict("-Wno-unused-parameter"),
)

# The optimizer after mcg: see top/thumb.c.
cprogram(
    name="top",
    cflags=strict("-Wshadow"),
    srcs=[
        "./top/thumb.c",
        "./top/flow.c",
        "./top/values.c",
        "./top/args.c",
        "./top/frame.c",
        "./top/thumb.h",
    ],
)
