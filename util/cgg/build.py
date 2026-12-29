from build.ab import simplerule, Targets, Rule
from build.c import cprogram, cppfile
from build.yacc import bison, flex
from glob import glob
from mach.strict import strict

bison(name="cggparser", src="./bootgram.y")
flex(name="cgglexer", src="./bootlex.l")

cprogram(
    name="cgg",
    srcs=(["./main.c", "./booth.h", ".+cggparser", ".+cgglexer"]),
    deps=["modules/src/data", "h", "modules/src/em_data"],
    cflags=strict("-Wno-unused-parameter"),
)


@Rule
def cgg(self, name, srcs: Targets = [], deps: Targets = [], cflags=[]):
    cpptable = cppfile(
        name=f"{self.localname}/cpptable", srcs=srcs, deps=deps, cflags=cflags
    )

    simplerule(
        replaces=self,
        ins=["util/cgg", cpptable],
        outs=["=tables.c", "=tables.h"],
        # Write straight into this rule's directory: cgg defaults to
        # ./tables.c and ./tables.h, so two cgg rules (z80, 6500) running
        # in parallel in the build root overwrote and moved each other's
        # output ("mv: rename tables.c ...: No such file or directory").
        commands=["$[ins[0]] -c$[outs[0]] -h$[outs[1]] $[ins[1:]]"],
        label="CGG",
    )
