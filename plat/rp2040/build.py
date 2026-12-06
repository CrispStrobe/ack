from build.ab import export, simplerule
from build.ack import ackcfile
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as
build_mcg = importlib.import_module("mach.proto.mcg.build").build_mcg

build_as(name="as", arch="thumb")
build_mcg(name="mcg", arch="thumb")

# build_plat_libs() would also demand the whole C/Pascal/Modula-2 library set
# for rp2040, and that build stops in lang/cem/libcc.ansi (armv6-m has too few
# registers for printf's phi values; see NOTES-RP2040.md).  The EM runtime and
# the section markers are what every program links, so they are exported here
# directly and the language libraries stay a separate, currently blocked
# target.

ackcfile(name="boot", srcs=["./boot.s"], plat="rp2040")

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
        "$(PLATIND)/descr/rp2040": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/rp2040/boot.o": ".+boot",
        "$(PLATIND)/rp2040/boot2.bin": ".+boot2",
        "$(PLATIND)/rp2040/libsys.a": "./libsys",
        "$(PLATIND)/rp2040/libem.a": "mach/thumb/libem+lib_rp2040",
        "$(PLATIND)/rp2040/libend.a": "mach/thumb/libend+lib_rp2040",
    },
    deps=[".+tools", "util/ack+all", "plat/rp2040/include+all"],
)
