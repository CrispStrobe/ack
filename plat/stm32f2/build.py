from build.ab import export
from build.ack import ackcfile
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_mcg = importlib.import_module("mach.proto.mcg.build").build_mcg

build_as(name="as", arch="thumb")
build_mcg(name="mcg", arch="thumb")

# The STM32F2 platform shares the ARMv6-M Thumb code generator with the
# other Cortex-M platforms.  It ships the C runtime and the semihosting
# console/startup; the other front-end runtimes have not been qualified.

ackcfile(name="boot", srcs=["./boot.s"], plat="stm32f2")

export(
    name="libs",
    items={
        "$(PLATIND)/stm32f2/libem.a": "mach/thumb/libem+lib_stm32f2",
        "$(PLATIND)/stm32f2/libend.a": "mach/thumb/libend+lib_stm32f2",
    },
    deps=["lang/cem/libcc.ansi+all_stm32f2"],
)

export(
    name="tools",
    items={
        "$(PLATDEP)/stm32f2/as$(EXT)": ".+as",
        "$(PLATDEP)/stm32f2/mcg$(EXT)": ".+mcg",
        "$(PLATDEP)/stm32f2/top$(EXT)": "mach/thumb+top",
        "$(PLATIND)/descr/stm32f2": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/stm32f2/boot.o": ".+boot",
        "$(PLATIND)/stm32f2/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+libs", "util/ack+all", "plat/stm32f2/include+all"],
)
