from build.ab import export
from build.ack import ackcfile
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_mcg = importlib.import_module("mach.proto.mcg.build").build_mcg

build_as(name="as", arch="thumb")
build_mcg(name="mcg", arch="thumb")

# The platform ships the C runtime only: libem (the helpers the table calls),
# libend (the _end/_edata/_etext symbols) and the C library, which
# lang/cem/libcc.ansi builds for every platform through
# `+all_mps2an385`.  build_plat_libs() would also build the Pascal, Modula-2,
# BASIC and Fortran libraries, none of which have been qualified for
# ARMv6-M, and their sources do not build for it yet.

ackcfile(name="boot", srcs=["./boot.s"], plat="mps2an385")

export(
    name="libs",
    items={
        "$(PLATIND)/mps2an385/libem.a": "mach/thumb/libem+lib_mps2an385",
        "$(PLATIND)/mps2an385/libend.a": "mach/thumb/libend+lib_mps2an385",
    },
    deps=["lang/cem/libcc.ansi+all_mps2an385"],
)

export(
    name="tools",
    items={
        "$(PLATDEP)/mps2an385/as$(EXT)": ".+as",
        "$(PLATDEP)/mps2an385/mcg$(EXT)": ".+mcg",
        "$(PLATDEP)/mps2an385/top$(EXT)": "mach/thumb+top",
        "$(PLATIND)/descr/mps2an385": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/mps2an385/boot.o": ".+boot",
        "$(PLATIND)/mps2an385/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+libs", "util/ack+all", "plat/mps2an385/include+all"],
)
