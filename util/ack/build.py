from build.ab import export, simplerule
from build.c import cprogram, hostcprogram
from build.utils import test
from mach.strict import strict

hostcprogram(
    name="mktables",
    srcs=["./mktables.c"],
    cflags=["-DNORCSID", *strict("-Wno-unused-parameter")],
)

simplerule(
    name="tables",
    ins=[
        ".+mktables",
        "lib/descr/fe",
    ],
    outs=["=dmach.c", "=intable.c"],
    commands=["$[ins[0]] lib", "mv dmach.c intable.c $[dir]"],
)

cprogram(
    name="ack",
    srcs=[
        "./data.c",
        "./files.c",
        "./grows.c",
        "./list.c",
        "./main.c",
        "./rmach.c",
        "./run.c",
        "./scan.c",
        "./svars.c",
        "./trans.c",
        "./util.c",
        "./ack.h",
        "./data.h",
        "./dmach.h",
        "./grows.h",
        "./list.h",
        "./trans.h",
        "./version.h",
        ".+tables",
    ],
    deps=[
        "h",
        "modules/src/data",
        "modules/src/system",
    ],
    cflags=["-DNORCSID", *strict("-Wno-unused-parameter")],
)

export(
    name="all",
    items={
        "$(INSDIR)/bin/ack$(EXT)": ".+ack",
        "$(INSDIR)/share/man/man1/ack.1": "./ack.1.X",
        "$(PLATIND)/descr/fe": "lib/descr/fe",
    },
)

test(
    name="test",
    ins=[
        ".+ack",
        ".+mktables",
        "scripts/test-ack-driver.py",
    ],
    commands=[
        "python3 $[ins[2]] --ack $[ins[0]] --mktables $[ins[1]]",
    ],
)
