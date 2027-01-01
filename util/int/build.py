from build.ab import export, simplerule
from build.c import hostclibrary, hostcprogram
from build.utils import test
from glob import glob
from mach.strict import strict

hostcprogram(
    name="mkswitch",
    srcs=["./switch/mkswitch.c", "./switch/readspec.h"],
    cflags=strict("-Wno-unused-parameter"),
)
hostcprogram(
    name="mkiswitch",
    srcs=["./switch/mkiswitch.c", "./switch/readspec.h"],
    deps=["modules/src/em_data", "h"],
    cflags=strict("-Wno-unused-parameter"),
)

for name, tool, prefix in (("DoCases", "mkiswitch", "Do"),
                           ("PrCases", "mkswitch", "Pr")):
    simplerule(name=name, ins=[f".+{tool}", "etc/ip_spec.t"], outs=["=" + name],
               commands=[f"$[ins[0]] {prefix} $[ins[1]] $[outs[0]]"])

for name, source in (("warn.h", "doc/int/appA"), ("warn_msg", "doc/int/appA"),
                     ("trap_msg", "etc/traps")):
    simplerule(name=name.replace(".", "_"), ins=["./gen_messages.py", source],
               outs=["=" + name], commands=[f"$(PYTHON) $[ins[0]] {name} $[ins[1]] $[outs[0]]"])

hostclibrary(
    name="interpreter",
    hdrs={"host.h": "./host.h"},
    srcs=(sorted(glob("util/int/*.c")) + sorted(glob("util/int/*.h"))
          + [".+DoCases", ".+PrCases", ".+warn_h", ".+warn_msg", ".+trap_msg"]),
    deps=["modules/src/em_data", "modules/src/em_hostio", "h"],
    cflags=strict("-Wno-unused-parameter"),
)

hostcprogram(name="int", srcs=["./host/main.c"],
             deps=[".+interpreter"], ldflags=["-lm"],
             cflags=strict("-Wno-unused-parameter"))
hostcprogram(name="test-nice", srcs=["./host/main.c", "tests/external-em/nice.c"],
             deps=[".+interpreter"], ldflags=["-lm"],
             cflags=strict("-Wno-unused-parameter"))
hostcprogram(name="em_a68s44", srcs=["./host/a68s44.c"],
             deps=[".+interpreter", "h"], ldflags=["-lm"],
             cflags=strict("-Wno-unused-parameter"))
hostcprogram(name="em_a68s24", srcs=["./host/a68s44.c"],
             cflags=["-DACK_A68_MODEL=24"] + strict("-Wno-unused-parameter"),
             deps=[".+interpreter", "h"], ldflags=["-lm"])

export(name="all", items={"$(PLATDEP)/em_int$(EXT)": ".+int"})
export(name="a68s44", items={"$(PLATDEP)/em_a68s44$(EXT)": ".+em_a68s44"})
export(name="a68s24", items={"$(PLATDEP)/em_a68s24$(EXT)": ".+em_a68s24"})

test(
    name="test",
    ins=[
        ".+int",
        "scripts/test-int-hardening.py",
    ],
    commands=[
        "python3 $[ins[1]] --int $[ins[0]]",
    ],
)
