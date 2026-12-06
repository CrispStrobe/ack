from build.ab import export
from build.ack import ackcfile, exportheaders
from mach.proto.ncg.build import build_ncg
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

# The m68k4 table emits the traditional MC68000 assembly syntax
# (offset(An), not (offset,An)) and the MC68000 ensemble of instructions.
# The m68k2 assembler is the matching 68000-only assembler: it rejects
# MC68020-only mnemonics by construction.
build_as(name="as", arch="m68k2")
build_ncg(
    name="ncg",
    arch="m68k4",
    # Reuse the m68020 table in 68000 mode.  TBL68000 selects the
    # MC68000/MC68010 addressing modes and the libem multiply/divide help
    # routines; TBL68881 is deliberately not defined (no FPU on a 68000).
    table="mach/m68020/ncg/table",
    cflags=["-DWORD_SIZE=4", "-DTBL68000=1"],
)
build_plat_libs(name="plat_libs", arch="m68k4", plat="linux68000")

ackcfile(name="boot", srcs=["./boot.s"], plat="linux68000")

export(
    name="tools",
    items={
        "$(PLATDEP)/linux68000/as$(EXT)": ".+as",
        "$(PLATDEP)/linux68000/ncg$(EXT)": ".+ncg",
        "$(PLATIND)/descr/linux68000": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/linux68000/boot.o": ".+boot",
        "$(PLATIND)/linux68000/libsys.a": "./libsys",
    },
    deps=[
        ".+tools",
        ".+plat_libs",
        "util/ack+all",
        "plat/linux68000/include+all",
    ],
)
