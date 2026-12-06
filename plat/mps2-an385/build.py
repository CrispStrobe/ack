from build.ab import export
from build.ack import ackcfile
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_mcg = importlib.import_module("mach.proto.mcg.build").build_mcg

build_as(name="as", arch="thumb")
build_mcg(name="mcg", arch="thumb")
build_plat_libs(name="plat_libs", arch="thumb", plat="mps2-an385")

ackcfile(name="boot", srcs=["./boot.s"], plat="mps2-an385")

export(
    name="tools",
    items={
        "$(PLATDEP)/mps2-an385/as$(EXT)": ".+as",
        "$(PLATDEP)/mps2-an385/mcg$(EXT)": ".+mcg",
        "$(PLATIND)/descr/mps2-an385": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/mps2-an385/boot.o": ".+boot",
        "$(PLATIND)/mps2-an385/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+plat_libs", "util/ack+all", "plat/mps2-an385/include+all"],
)
