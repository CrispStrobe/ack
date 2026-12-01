from build.ab import export
from build.config import IS_WINDOWS
import os
from os.path import *
from glob import glob

_plats = os.getenv("PLATS")
if _plats == "all":
    PLATS = {dirname(p) for p in glob("*/build.py", root_dir="plat")}
else:
    PLATS = set(_plats.split(" "))

# The historical Algol frontend is itself a real EM44 program. Its bootstrap
# uses the native EM interpreter, so any selected Algol target also needs this
# host-independent C/Pascal runtime; no target CPU emulator is a build tool.
A68_PLATS = ({"em44", "linux386", "linux68k", "linuxppc", "linuxmips", "osx386", "osxppc",
              "msdos386", "qemuppc"} if not IS_WINDOWS else set())
if IS_WINDOWS and "em44" in PLATS:
    print("EM44 and native Algol bootstrap require the POSIX EM host; skipping on Windows.")
    PLATS.discard("em44")
if set(PLATS) & A68_PLATS:
    PLATS = set(PLATS) | {"em44"}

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

export(
    name="all",
    deps=(
        [".+compiler", "examples+all", "mach/i51+as", "mach/i51+be"]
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
