from build.ab import export, simplerule
from build.ack import ackcfile
from mach.proto.ncg.build import build_ncg
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

build_plat_libs(name="plat_libs", arch="em22", plat="emvm", is_em=True)

# Use the existing EMVM libraries, startup and checked EGO settings.
# Keep the generic optimizer's optional shift/add expansion off in both passes.
simplerule(
    name="direct_multiply",
    ins=["./descr"],
    outs=["=emvm-mul"],
    commands=["sed 's/^var MACHOPT_F=-m8/var MACHOPT_F=-m0/' $[ins] > $[outs]"],
)

export(
    name="tools",
    items={
        "$(PLATIND)/descr/emvm": "./descr",
        "$(PLATIND)/descr/emvm-mul": ".+direct_multiply",
    },
    deps=["util/ass"],
)

export(
    name="all",
    items={
        "$(PLATIND)/emvm/libsys.a": "./libsys",
    },
    deps=[
        ".+tools",
        ".+plat_libs",
        "util/ack+all",
        "util/ass+all",
        "plat/emvm/include+all",
    ],
)
