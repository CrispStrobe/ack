from build.ab import export
from build.config import IS_WINDOWS
import os
from os.path import *
from glob import glob

_plats = os.getenv("PLATS")
if _plats == "all":
    PLATS = {dirname(p) for p in glob("*/build.py", root_dir="plat")}
    # Release archives and the Windows installer include the entire staging
    # directory. Keep the W5 prototype reachable only by an explicit build.
    PLATS.remove("osxarm64")
    export(name="osxarm64", deps=["plat/osxarm64+all"])
else:
    PLATS = set(_plats.split(" "))

# The historical Algol frontends are real EM programs. Their bootstrap
# uses the native EM interpreter, so any selected Algol target also needs this
# host-independent C/Pascal runtime; no target CPU emulator is a build tool.
A68_MODEL_PLATS = {
    "44": {"em44", "linux386", "linux68k", "linuxppc", "linuxmips", "osx386", "osxppc",
           "msdos386", "qemuppc"},
    "24": {"em24", "minix68k"},
} if not IS_WINDOWS else {}
A68_PLATS = set().union(*A68_MODEL_PLATS.values())
A68_MODELS = {model for model, plats in A68_MODEL_PLATS.items() if set(PLATS) & plats}
if IS_WINDOWS:
    for plat in ("em24", "em44"):
        if plat in PLATS:
            print(plat + " and native Algol bootstrap require the POSIX EM host; skipping on Windows.")
            PLATS.discard(plat)
PLATS = set(PLATS) | {"em" + model for model in A68_MODELS}

if IS_WINDOWS and ("cpm" in PLATS):
    print(
        "Warning: the cpm plat can't be built on Windows because of reasons; skipping."
    )
    PLATS.discard("cpm")
print("Building plats: " + (" ".join(PLATS)))

# This is the list of which plats to test.
TEST_PLATS = [
    "cpm",
    "linux68k",
    "linuxppc",
    "em22",
    "emvm",
    "pc86",
    "z80bench",
]

# This contains the platform-independent host tooling required to build the plats.
export(
    name="common",
    deps=[
        "lang/cem/cemcom.ansi+all",
        "lang/cem/cpp.ansi+all",
        "lang/basic/src+all",
        "lang/fortran/comp+all",
        "lang/m2/comp+all",
        "lang/occam/comp+all",
        "lang/pc/comp+all",
        "util/ack+all",
        "util/amisc+all",
        "util/arch+all",
        "util/ego+all",
        "util/led+all",
        "util/misc+all",
        "util/opt+all",
    ],
)

export(
    name="compiler",
    deps=([".+common"] + [f"plat/{p}+all" for p in PLATS]),
)

# The full checked EM interpreter is an optional POSIX host tool.
export(name="em-interpreter", deps=["util/int+all"])

# EM smoke tests need only C, Pascal and Modula-2 runtimes. The driver
# test also uses the host Occam frontend and its installed include files.
if {"em22", "em44"} <= PLATS:
    export(name="quick-tools", deps=[
        ".+common", ".+em-interpreter", "lang/occam/headers+all", "plat/em44+bootstrap",
        "plat/em22+bootstrap", "lang/m2/libm2+all_em22", "lang/m2/libm2+all_em44",
    ])

# The e6800 suite requires an external emulator and is run explicitly.
if "e6800" in PLATS:
    export(name="e6800-tests", deps=["plat/e6800/tests+tests"])

# The RP2040 (Raspberry Pi Pico) platform: the Thumb assembler and code
# generator, the boot2 blob, the startup and the EM runtime.  Its `all` is
# discovered from plat/*/build.py like every other platform (build it with
# `make plat/rp2040/+all`); naming it here keeps it reachable from a parent
# build file.  The C library for it is not part of that yet --
# lang/cem/libcc.ansi does not compile for ARMv6-M (NOTES-RP2040.md).
# Only when the platform is configured: a build with a restricted PLATS
# (the DOS/CP/M compile matrix) has no mach/thumb/libem+lib_rp2040.
if "rp2040" in PLATS:
    export(name="rp2040", deps=["plat/rp2040+all"])

# Release documentation and the i51 assembler front end, installed next to the
# compiler so a release package or the Windows installer carries them.
# i51asm and its helpers keep their source-tree layout under share/ack/i51asm:
# asm51toack.py finds mach/i51/parts/mcs51.json and its sibling scripts there.
export(
    name="release-files",
    items={
        "$(INSDIR)/share/doc/ack/Copyright": "./Copyright",
        "$(INSDIR)/share/doc/ack/README.md": "./README.md",
        "$(INSDIR)/share/doc/ack/CHANGELOG.md": "./CHANGELOG.md",
        "$(INSDIR)/share/doc/ack/I51-ASM.md": "./doc/I51-ASM.md",
        "$(INSDIR)/share/doc/ack/I51-LANGUAGES.md": "./doc/I51-LANGUAGES.md",
        "$(INSDIR)/share/doc/ack/I51-PARITY.md": "./doc/I51-PARITY.md",
        "$(PLATIND)/i51asm/scripts/i51asm": "./scripts/i51asm",
        "$(PLATIND)/i51asm/scripts/asm51toack.py": "./scripts/asm51toack.py",
        "$(PLATIND)/i51asm/scripts/sdas2ack.py": "./scripts/sdas2ack.py",
        "$(PLATIND)/i51asm/scripts/i51-aout2ihx.py": "./scripts/i51-aout2ihx.py",
        "$(PLATIND)/i51asm/mach/i51/parts/mcs51.json": "./mach/i51/parts/mcs51.json",
    },
)

export(
    name="all",
    deps=(
        [
            ".+compiler",
            ".+release-files",
            "examples+all",
            "mach/i51+as",
            "mach/i51+be",
            "mach/thumb+mcg",
            "mach/thumb+as",
            "mach/z80+as",
            "mach/z80+cg",
            "mach/6500+as",
            "mach/6500+cg",
            # The AVR code generator is built (and compiled in CI) before any
            # plat/Avr exists; see doc/AVR-FEASIBILITY.md.
            "mach/avr+as",
            "mach/avr+mcg",
        ]
        + (
            []
            if IS_WINDOWS
            else ["modules/src/flt_arith+test", "lang/cem/cpp.ansi+test"]
        )
        + (
            []
            if IS_WINDOWS
            else [f"plat/{p}/tests" for p in TEST_PLATS if p in PLATS]
        )
    ),
)
