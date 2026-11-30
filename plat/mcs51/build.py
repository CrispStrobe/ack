from build.ab import export
from build.ack import ackcfile
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

build_as(name="as", arch="i51")
build_plat_libs(name="plat_libs", arch="i51", plat="mcs51")

ackcfile(name="boot", srcs=["./boot.s"], plat="mcs51")

export(
    name="tools",
    items={
        "$(PLATDEP)/mcs51/as$(EXT)": ".+as",
        "$(PLATDEP)/mcs51/be$(EXT)": "mach/i51+be",
        "$(PLATIND)/descr/mcs51": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/mcs51/boot.o": ".+boot",
        "$(PLATIND)/mcs51/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+plat_libs", "util/ack+all", "plat/mcs51/include+all"],
)
