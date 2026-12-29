from build.ab import export
from build.c import cprogram
from build.yacc import flex
from glob import glob
from mach.strict import strict
from util.LLgen.build import llgen

llgen(name="llgen", srcs=["./occam.g"])
flex(name="lexer", src="./lex.l")

cprogram(
    name="em_occam",
    srcs=(sorted(glob("lang/occam/comp/*.c"))
          + sorted(glob("lang/occam/comp/*.h"))
          + [".+llgen", ".+lexer"]),
    deps=["h", "modules/h", "modules/src/system",
          "modules/src/em_code+lib_k", "modules/src/em_data",
          "modules/src/em_mes"],
    cflags=strict("-Wno-unused-parameter"),
)

export(name="all", items={"$(PLATDEP)/em_occam$(EXT)": ".+em_occam"})
