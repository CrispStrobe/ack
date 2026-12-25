import importlib

from mach.proto.mcg.build import build_mcg
from mach.strict import strict

# The assembler (mach/avr/as).  The AVR encodings depend on the operand shape
# (one register, two registers, an immediate spread over two nibbles), so the
# grammar encodes them by hand instead of from an instructions.dat table; see
# doc/AVR-FEASIBILITY.md section 11.
build_as = importlib.import_module("mach.proto.as.build").build_as
build_as(name="as", arch="avr")

# AVR (ATmega328P: Arduino Nano/Uno) code generator.
#
# EM22 model (16-bit int and pointers, 32-bit long).
build_mcg(
    name="mcg",
    arch="avr",
    arch_cflags=strict("-Wno-unused-parameter"),
    srcs=[
        "mach/avr/mcg/avr.h",
        "mach/avr/mcg/simplify_internal.h",
        "mach/avr/mcg/expand.c",
        "mach/avr/mcg/analysis.c",
        "mach/avr/mcg/value.c",
        "mach/avr/mcg/propagate.c",
        "mach/avr/mcg/simplify.c",
        "mach/avr/mcg/slots.c",
        "mach/avr/mcg/lower.c",
        "mach/avr/mcg/layout.c",
        "mach/avr/mcg/outline.c",
        "mach/avr/mcg/verify.c",
    ],
)

