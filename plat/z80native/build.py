from build.ab import export
from build.ack import ackcfile, exportheaders
from mach.proto.cg.build import build_cg
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

# A genuine Z80 platform: the same bench machine as plat/z80bench (32 KB ROM
# at 0x0000, 32 KB RAM at 0x8000, port 0), but generated with the old-style
# Z80 code generator instead of the 8080 ncg.  The descr has no "asopt" step:
# mach/z80/top is an 8080 peephole table and would rewrite the cg's Z80
# mnemonics into 8080 ones the Z80 assembler rejects.

build_as(name="as", arch="z80")
build_cg(name="cg", arch="z80")
build_plat_libs(name="plat_libs", arch="z80", plat="z80native")

ackcfile(name="boot", srcs=["./boot.s"], plat="z80native")

export(
    name="tools",
    items={
        "$(PLATDEP)/z80native/as$(EXT)": ".+as",
        "$(PLATDEP)/z80native/cg$(EXT)": ".+cg",
        "$(PLATIND)/descr/z80native": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/z80native/boot.o": ".+boot",
        "$(PLATIND)/z80native/libsys.a": "./libsys",
    }
    | exportheaders("./include", prefix="$(PLATIND)/z80native/include"),
    deps=[".+tools", ".+plat_libs", "util/ack+all"],
)
