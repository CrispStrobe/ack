from build.ab import simplerule
from build.c import hostcprogram
from build.config import IS_WINDOWS
from mach.strict import strict

simplerule(
    name="optab",
    ins=["./gen_optab.py", "etc/ip_spec.t", "h/em_table"],
    outs=["=optab.h"],
    commands=["$(PYTHON) $[ins[0]] $[ins[1]] $[ins[2]] $[outs[0]]"],
)

hostcprogram(
    name="emvm",
    cflags=strict("-Wno-unused-parameter"),
    srcs=["./host.c", "./emvm.c", "./emvm.h", ".+optab"],
)

# The original target remains the UART-sized core used by SDCC/8051 builds.
# This additional host has real POSIX/Emscripten files, pipes and terminals.
if not IS_WINDOWS:
    hostcprogram(
        name="emvm_host",
        srcs=["./host.c", "./emvm.c", "./emvm.h", ".+optab",
              "./hostio.c", "./hosttty.c", "./emvm_hostio.h"],
        deps=["modules/src/em_hostio", "h"],
        cflags=["-DEMVM_HOST_IO"] + strict("-Wno-unused-parameter", "-Wno-deprecated-declarations"),
    )
