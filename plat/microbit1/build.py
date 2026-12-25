from build.ab import export
from build.ack import ackcfile
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_mcg = importlib.import_module("mach.proto.mcg.build").build_mcg

build_as(name="as", arch="thumb")
build_mcg(name="mcg", arch="thumb")

# The micro:bit v1 (nRF51822) platform shares the ARMv6-M Thumb code generator with the
# other Cortex-M platforms.  It ships the C runtime and the semihosting
# console/startup; the other front-end runtimes have not been qualified.

ackcfile(name="boot", srcs=["./boot.s"], plat="microbit1")

export(
    name="libs",
    items={
        "$(PLATIND)/microbit1/libem.a": "mach/thumb/libem+lib_microbit1",
        "$(PLATIND)/microbit1/libend.a": "mach/thumb/libend+lib_microbit1",
    },
    deps=["lang/cem/libcc.ansi+all_microbit1"],
)

export(
    name="tools",
    items={
        "$(PLATDEP)/microbit1/as$(EXT)": ".+as",
        "$(PLATDEP)/microbit1/mcg$(EXT)": ".+mcg",
        "$(PLATDEP)/microbit1/top$(EXT)": "mach/thumb+top",
        "$(PLATIND)/descr/microbit1": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/microbit1/boot.o": ".+boot",
        "$(PLATIND)/microbit1/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+libs", "util/ack+all", "plat/microbit1/include+all"],
)
