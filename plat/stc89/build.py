from build.ab import export
from build.ack import ackcfile
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

build_as(name="as", arch="i51")
build_plat_libs(name="plat_libs", arch="i51", plat="stc89")

ackcfile(name="boot", srcs=["./boot.s"], plat="stc89")

export(
    name="tools",
    items={
        "$(PLATDEP)/stc89/as$(EXT)": ".+as",
        "$(PLATDEP)/stc89/be$(EXT)": "mach/i51+be",
        "$(PLATIND)/descr/stc89": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/stc89/boot.o": ".+boot",
        "$(PLATIND)/stc89/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+plat_libs", "util/ack+all", "plat/stc89/include+all"],
)
