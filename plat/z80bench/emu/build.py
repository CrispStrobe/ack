from build.c import hostcprogram

hostcprogram(
    name="emu",
    srcs=[
        "./main.c",
        "plat/cpm/emu/intel_8080_emulator.c",
        "plat/cpm/emu/intel_8080_emulator.h",
    ],
)
