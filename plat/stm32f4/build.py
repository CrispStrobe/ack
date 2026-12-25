from build.ab import export
from build.ack import ackcfile
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_mcg = importlib.import_module("mach.proto.mcg.build").build_mcg

build_as(name="as", arch="thumb")
build_mcg(name="mcg", arch="thumb")

# The STM32F4 platform shares the ARMv6-M Thumb code generator with the
# other Cortex-M platforms.  It ships the C runtime and the semihosting
# console/startup; the other front-end runtimes have not been qualified.

ackcfile(name="boot", srcs=["./boot.s"], plat="stm32f4")

export(
    name="libs",
    items={
        "$(PLATIND)/stm32f4/libem.a": "mach/thumb/libem+lib_stm32f4",
        "$(PLATIND)/stm32f4/libend.a": "mach/thumb/libend+lib_stm32f4",
    },
    deps=["lang/cem/libcc.ansi+all_stm32f4"],
)

export(
    name="tools",
    items={
        "$(PLATDEP)/stm32f4/as$(EXT)": ".+as",
        "$(PLATDEP)/stm32f4/mcg$(EXT)": ".+mcg",
        "$(PLATDEP)/stm32f4/top$(EXT)": "mach/thumb+top",
        "$(PLATIND)/descr/stm32f4": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/stm32f4/boot.o": ".+boot",
        "$(PLATIND)/stm32f4/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+libs", "util/ack+all", "plat/stm32f4/include+all"],
)
