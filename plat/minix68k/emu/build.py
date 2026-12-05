"""Optional native application-ABI pilot; not part of the target distribution.

Reuse the existing vendored CPU sources and their generated engine unchanged.
Musashi's core license and the separate SoftFloat 2b notice remain applicable.
"""

from build.c import hostcprogram

hostcprogram(
    name="emu",
    srcs=[
        "plat/linux68k/emu+m68k_engine",
        "./runner.c",
        "./sim.h",
        "plat/linux68k/emu/musashi/softfloat/softfloat.c",
        "plat/linux68k/emu/musashi/softfloat/softfloat-macros",
        "plat/linux68k/emu/musashi/softfloat/softfloat-specialize",
    ],
    deps=["plat/linux68k/emu+support"],
    cflags=["-DM68K_COMPILE_FOR_MAME=0"],
    ldflags=["-lm"],
)
