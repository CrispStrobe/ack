from build.ab import export
from build.ack import ackcfile, ackclibrary
from build.archive import sorted_glob
from mach.proto.ncg.build import build_ncg
from plat.build import build_plat_libs
import importlib

build_as = importlib.import_module("mach.proto.as.build").build_as

build_as(name="as", arch="m68k2")
build_ncg(
    name="ncg",
    arch="m68020",
    cflags=["-DWORD_SIZE=2", "-DTBL68000=1"],
)
build_plat_libs(name="plat_libs", arch="m68k2", plat="minix68k")

ackcfile(name="boot", srcs=["./boot.s"], plat="minix68k")

# Keep the 68881 archive and the bounded base-68000 profile independently
# selectable. Any EM helper missing from the software profile fails at link.
fp = "mach/proto/fp"
softfloat_kernels = (
    "extend", "compact", "nrm_ext", "shifter", "zrf4", "zrf8", "add_ext",
    "sub_ext", "sft_ext", "adder", "mul_ext", "div_ext", "cmf8", "cfi", "fef8",
)
ackclibrary(
    name="libem-softfloat",
    plat="minix68k",
    srcs=[
        source
        for source in sorted_glob("mach/m68k2/libem/*.s")
        if source != "mach/m68k2/libem/fp68881.s"
    ] + [
        "./fparith.s", "./arith8.c",
        "./fpconv.s", "./convsoft.c",
        *(f"{fp}/{name}.c" for name in softfloat_kernels), f"{fp}/fptrp.e",
    ],
    cflags=["-O0", f"-I{fp}", "-Imach/m68k2/libfp", "-DEM_WSIZE=2", "-DEM_PSIZE=4"],
    deps=["h", *sorted_glob(f"{fp}/*.h"), "mach/m68k2/libfp/byte_order.h"],
)

# Optional native application-ABI pilot.  This registers an explicit build
# target without making the emulator a compiler or distribution dependency.
export(name="pilot-emu", deps=["./emu+emu"])

export(
    name="tools",
    items={
        "$(PLATDEP)/minix68k/as$(EXT)": ".+as",
        "$(PLATDEP)/minix68k/ncg$(EXT)": ".+ncg",
        "$(PLATDEP)/minix68k/cv$(EXT)": "./cv",
        "$(PLATIND)/descr/minix68k": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/minix68k/boot.o": ".+boot",
        "$(PLATIND)/minix68k/libem-softfloat.a": ".+libem-softfloat",
        "$(PLATIND)/minix68k/libsys.a": "./libsys",
    },
    deps=[
        ".+tools",
        ".+plat_libs",
        "util/ack+all",
        "plat/minix68k/include+all",
    ],
)
