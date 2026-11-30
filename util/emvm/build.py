from build.ab import simplerule
from build.c import hostcprogram

simplerule(
    name="optab",
    ins=["./gen_optab.py", "etc/ip_spec.t", "h/em_table"],
    outs=["=optab.h"],
    commands=["$(PYTHON) $[ins[0]] $[ins[1]] $[ins[2]] $[outs[0]]"],
)

hostcprogram(
    name="emvm",
    srcs=["./host.c", "./emvm.c", "./emvm.h", ".+optab"],
)
