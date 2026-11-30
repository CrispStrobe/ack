from build.ab import export, simplerule
from build.c import hostcprogram
from glob import glob

hostcprogram(name="mkswitch", srcs=["./switch/mkswitch.c"])
hostcprogram(name="mkiswitch", srcs=["./switch/mkiswitch.c"],
             deps=["modules/src/em_data", "h"])

for name, tool, prefix in (("DoCases", "mkiswitch", "Do"),
                           ("PrCases", "mkswitch", "Pr")):
    simplerule(name=name, ins=[f".+{tool}", "etc/ip_spec.t"], outs=["=" + name],
               commands=[f"$[ins[0]] {prefix} $[ins[1]] $[outs[0]]"])

for name, source in (("warn.h", "doc/int/appA"), ("warn_msg", "doc/int/appA"),
                     ("trap_msg", "etc/traps")):
    simplerule(name=name.replace(".", "_"), ins=["./gen_messages.py", source],
               outs=["=" + name], commands=[f"$(PYTHON) $[ins[0]] {name} $[ins[1]] $[outs[0]]"])

hostcprogram(
    name="int",
    srcs=(sorted(glob("util/int/*.c")) + sorted(glob("util/int/*.h"))
          + [".+DoCases", ".+PrCases", ".+warn_h", ".+warn_msg", ".+trap_msg"]),
    deps=["modules/src/em_data", "h"],
    ldflags=["-lm"],
)

export(name="all", items={"$(PLATDEP)/em_int$(EXT)": ".+int"})
