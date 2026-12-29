from build.ab import Rule, Target, simplerule
from build.c import hostcprogram
from mach.strict import strict

hostcprogram(
    name="tabgen",
    srcs=["./tabgen.c"],
    cflags=strict("-Wno-unused-parameter"),
)


@Rule
def tabgen(self, name, src: Target):
    simplerule(
        replaces=self,
        ins=["util/cmisc+tabgen", src],
        outs=[f"={self.localname}.c"],
        commands=["$[ins[0]] -f$[ins[1]] > $[outs]"],
        label="TABGEN",
    )
