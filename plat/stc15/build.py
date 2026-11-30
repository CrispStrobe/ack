from build.ab import export
from build.ack import ackcfile
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

build_as(name="as", arch="i51")
build_plat_libs(name="plat_libs", arch="i51", plat="stc15")

ackcfile(name="boot", srcs=["./boot.s"], plat="stc15")

export(
    name="tools",
    items={
        "$(PLATDEP)/stc15/as$(EXT)": ".+as",
        "$(PLATDEP)/stc15/be$(EXT)": "mach/i51+be",
        "$(PLATIND)/descr/stc15": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/stc15/boot.o": ".+boot",
        "$(PLATIND)/stc15/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+plat_libs", "util/ack+all", "plat/stc15/include+all"],
)
