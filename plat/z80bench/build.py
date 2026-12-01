from build.ab import export
from build.ack import ackcfile, exportheaders
from mach.proto.ncg.build import build_ncg
from mach.proto.top.build import build_top
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

# No USE_I80_RSTS: the RST vectors live in ROM, and the CP/M runtime's
# .rst_init installs them by writing to low memory at startup.

build_as(name="as", arch="i80")
build_ncg(name="ncg", arch="i80")
build_top(name="top", arch="i80")
build_plat_libs(name="plat_libs", arch="i80", plat="z80bench")

ackcfile(name="boot", srcs=["./boot.s"], plat="z80bench")

export(
    name="tools",
    items={
        "$(PLATDEP)/z80bench/as$(EXT)": ".+as",
        "$(PLATDEP)/z80bench/ncg$(EXT)": ".+ncg",
        "$(PLATDEP)/z80bench/top$(EXT)": ".+top",
        "$(PLATIND)/descr/z80bench": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/z80bench/boot.o": ".+boot",
        "$(PLATIND)/z80bench/libsys.a": "./libsys",
    }
    | exportheaders("./include", prefix="$(PLATIND)/z80bench/include"),
    deps=[".+tools", ".+plat_libs", "util/ack+all", "lang/occam/lib+all_z80bench"],
)
