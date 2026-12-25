from build.ab import export
from build.c import cprogram
from glob import glob
from mach.strict import strict

cprogram(
    name="led",
    srcs=sorted(glob("util/led/*.c")) + sorted(glob("util/led/*.h")),
    deps=[
        "h",
        "modules/src/data",
        "modules/src/object",
        "modules/src/string",
        "modules/src/system",
    ],
    cflags=strict("-Wno-unused-parameter"),
)

export(
    name="all",
    items={
        "$(PLATDEP)/em_led$(EXT)": ".+led",
        "$(INSDIR)/share/man/man6/led.6": "./led.6",
    },
)
