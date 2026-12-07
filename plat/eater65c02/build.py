from build.ab import export
from build.ack import ackcfile, exportheaders
from mach.proto.cg.build import build_cg
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

build_as(name="as", arch="6500")
build_cg(name="cg", arch="6500")
build_plat_libs(name="plat_libs", arch="6500", plat="eater65c02")

ackcfile(name="boot", srcs=["./boot.s"], plat="eater65c02")

export(
    name="tools",
    items={
        "$(PLATDEP)/eater65c02/as$(EXT)": ".+as",
        "$(PLATDEP)/eater65c02/cg$(EXT)": ".+cg",
        "$(PLATIND)/descr/eater65c02": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/eater65c02/boot.o": ".+boot",
        "$(PLATIND)/eater65c02/libsys.a": "./libsys",
    }
    | exportheaders("./include", prefix="$(PLATIND)/eater65c02/include"),
    deps=[
        ".+tools",
        ".+plat_libs",
        "util/ack+all",
        "util/amisc+all",
    ],
)
