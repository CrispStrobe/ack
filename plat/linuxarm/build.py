from build.ab import export
from build.ack import ackcfile
from mach.proto.ncg.build import build_ncg
from mach.proto.top.build import build_top
from mach.strict import strict
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

build_as(name="as", arch="arm")
build_ncg(name="ncg", arch="arm")
build_top(
    name="top",
    arch="arm",
    extra_cflags=strict("-Wshadow"),
    srcs=[
        "mach/arm/top/function.c",
        "mach/arm/top/function.h",
        "mach/arm/top/fn_internal.h",
        "mach/arm/top/fn_parse.c",
        "mach/arm/top/fn_reg.c",
        "mach/arm/top/fn_loop.c",
        "mach/arm/top/fn_arith.c",
        "mach/arm/top/fn_frame.c",
        "mach/arm/top/fn_late.c",
        "mach/arm/top/fn_args.c",
        "mach/arm/top/fn_verify.c",
    ],
)
build_plat_libs(name="plat_libs", arch="arm", plat="linuxarm")

ackcfile(name="boot", srcs=["./boot.s"], plat="linuxarm")

export(
    name="tools",
    items={
        "$(PLATDEP)/linuxarm/as$(EXT)": ".+as",
        "$(PLATDEP)/linuxarm/ncg$(EXT)": ".+ncg",
        "$(PLATDEP)/linuxarm/top$(EXT)": ".+top",
        "$(PLATIND)/descr/linuxarm": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/linuxarm/boot.o": ".+boot",
        "$(PLATIND)/linuxarm/libsys.a": "./libsys",
    },
    deps=[
        ".+tools",
        ".+plat_libs",
        "util/ack+all",
        "plat/linuxarm/include+all",
    ],
)
