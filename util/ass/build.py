from build.ab import export, simplerule
from build.c import cprogram, hostcprogram
from build.utils import test
from mach.strict import strict

hostcprogram(
    name="maktab",
    srcs=["./maktab.c"],
    deps=[
        "h",
        "modules/src/em_data",
    ],
    cflags=strict("-Wno-unused-parameter"),
)

simplerule(
    name="asstb",
    ins=[".+maktab", "etc/ip_spec.t"],
    outs=["=asstb.c"],
    commands=["$[ins] $[outs]"],
)

cprogram(
    name="ass",
    srcs=[
        "./ass00.c",
        "./ass30.c",
        "./ass40.c",
        "./ass50.c",
        "./ass60.c",
        "./ass70.c",
        "./ass80.c",
        "./assci.c",
        "./asscm.c",
        "./assda.c",
        "./assrl.c",
        "./ass00.h",
        "./assci.h",
        "./asscm.h",
        "./assex.h",
        "./assrl.h",
        ".+asstb",
    ],
    deps=[
        "h",
        "modules/src/em_data",
        "modules/src/data",
        "modules/src/system",
    ],
    cflags=strict("-Wno-unused-parameter"),
)

export(
    name="all",
    items={
        "$(PLATDEP)/em_ass$(EXT)": ".+ass",
        "$(INSDIR)/share/man/man6/em_ass.6": "./em_ass.6",
    },
)

test(
    name="test",
    ins=[
        ".+ass",
        ".+maktab",
        "scripts/test-ass-hardening.py",
        "etc/ip_spec.t",
    ],
    commands=[
        "python3 $[ins[2]] --ass $[ins[0]] --maktab $[ins[1]] --ip-spec $[ins[3]]",
    ],
)
