from build.ab import export, simplerule
from build.ack import ackcfile
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_mcg = importlib.import_module("mach.proto.mcg.build").build_mcg

build_as(name="as", arch="thumb")
build_mcg(name="mcg", arch="thumb")

# ANSI C, EM BASIC and Pascal share the board startup and UART console.

ackcfile(name="boot", srcs=["./boot.s"], plat="rp2040")
ackcfile(name="pascal_start", srcs=["./pascal-start.c"], plat="rp2040")

# boot2 is not linked into the image: the RP2040 bootrom reads it as a
# 256-byte blob and checks its CRC32, so it is assembled, linked on its own,
# flattened, padded and checksummed (tools/boot2crc.py).  aout2uf2 then puts
# the blob in front of the application (see descr).
simplerule(
    name="boot2obj",
    ins=[".+as", "./boot2.s"],
    outs=["=boot2.o"],
    commands=["$[ins[0]] -o $[outs[0]] $[ins[1]]"],
)
simplerule(
    name="boot2out",
    ins=["util/led+led", ".+boot2obj"],
    outs=["=boot2.out"],
    commands=["$[ins[0]] -o $[outs[0]] $[ins[1]]"],
)
simplerule(
    name="boot2",
    ins=["util/amisc+aout2bin", "./tools/boot2crc.py", ".+boot2out"],
    outs=["=boot2.bin"],
    commands=[
        "$[ins[0]] $[ins[2]] $[outs[0]]",
        "$(PYTHON) $[ins[1]] $[outs[0]]",
    ],
)

export(
    name="tools",
    items={
        "$(PLATDEP)/rp2040/as$(EXT)": ".+as",
        "$(PLATDEP)/rp2040/mcg$(EXT)": ".+mcg",
        "$(PLATDEP)/rp2040/top$(EXT)": "mach/thumb+top",
        "$(PLATIND)/descr/rp2040": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/rp2040/boot.o": ".+boot",
        "$(PLATIND)/rp2040/boot2.bin": ".+boot2",
        "$(PLATIND)/rp2040/pascal-start.o": ".+pascal_start",
        "$(PLATIND)/rp2040/libsys.a": "./libsys",
        "$(PLATIND)/rp2040/libem.a": "mach/thumb/libem+lib_rp2040",
        "$(PLATIND)/rp2040/libend.a": "mach/thumb/libend+lib_rp2040",
    },
    deps=[".+tools", "util/ack+all", "plat/rp2040/include+all",
          "lang/cem/libcc.ansi+all_rp2040", "lang/pc/libpc+all_rp2040",
          "lang/basic/lib+all_rp2040"],
)
