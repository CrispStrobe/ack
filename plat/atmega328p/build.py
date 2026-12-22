from build.ab import export, simplerule
from build.ack import ackcfile

# ATmega328P (Uno R3, Nano) at 16 MHz, integer C only. The default build
# leaves this platform out (build.py): use make plat/atmega328p/+all.

# The installed startup is boot.s with the section start markers. It enters C
# through __m_a_i_n, so that returning from main runs exit().
simplerule(
    name="bootsrc",
    ins=["./boot.s", "./probe-begin.s"],
    outs=["=boot.s"],
    commands=[
        "sed -e 's/call _main$/call __m_a_i_n/' -e '/^[.]extern/s/_main/__m_a_i_n/' $[ins] > $[outs]",
        "grep -q 'call __m_a_i_n' $[outs]",
    ],
)
ackcfile(name="boot", srcs=[".+bootsrc"], plat="atmega328p")

export(
    name="libs",
    items={
        "$(PLATIND)/atmega328p/libem.a": "mach/avr/libem+lib_atmega328p",
        "$(PLATIND)/atmega328p/libend.a": "mach/avr/libend+lib_atmega328p",
    },
    deps=["lang/cem/libcc.ansi+all_atmega328p"],
)

export(
    name="tools",
    items={
        "$(PLATDEP)/atmega328p/as$(EXT)": "mach/avr+as",
        "$(PLATDEP)/atmega328p/mcg$(EXT)": "mach/avr+mcg",
        "$(PLATIND)/descr/atmega328p": "./descr",
    },
)

export(
    name="all",
    items={
        "$(PLATIND)/atmega328p/boot.o": ".+boot",
        "$(PLATIND)/atmega328p/libsys.a": "./libsys",
    },
    deps=[".+tools", ".+libs", "util/ack+all", "util/amisc+all", "util/led+all",
          "plat/atmega328p/include+all"],
)
