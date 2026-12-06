from build.ab import export
from build.ack import ackcfile
from mach.proto.ncg.build import build_ncg
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

build_as(name="as", arch="i386")
build_ncg(name="ncg", arch="i386")
build_plat_libs(name="plat_libs", arch="i386", plat="win32")

ackcfile(name="boot", srcs=["./boot.s"], plat="win32")

export(
    name="tools",
    items={
        "$(PLATDEP)/win32/as$(EXT)": ".+as",
        "$(PLATDEP)/win32/ncg$(EXT)": ".+ncg",
        "$(PLATIND)/descr/win32": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/win32/boot.o": ".+boot",
        "$(PLATIND)/win32/libsys.a": "./libsys",
    },
    deps=[
        ".+tools",
        ".+plat_libs",
        "util/ack+all",
        "util/amisc+all",
        "plat/win32/include+all",
    ],
)
