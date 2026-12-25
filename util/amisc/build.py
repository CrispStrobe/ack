from build.ab import export
from build.c import cprogram
from mach.strict import strict

i = {}


def simpleprogram(name, srcs=None):
    p = cprogram(
        name=name,
        cflags=strict("-Wno-unused-parameter"),
        srcs=srcs or [f"./{name}.c"],
        deps=["h", "modules/src/object", "modules/src/system"],
    )

    i[f"$(INSDIR)/bin/{name}$(EXT)"] = p
    i[f"$(INSDIR)/share/man/man1/{name}.1"] = f"./{name}.1"


simpleprogram("aelflod")
simpleprogram("aihexlod")
simpleprogram("anm")
simpleprogram("apelod")
simpleprogram("a65lod")
simpleprogram("ashow")
simpleprogram("asize")
simpleprogram("aslod")
simpleprogram("aslod68")
simpleprogram("astrip")
# The image writers share the a.out section/symbol reader in aimage.c and all
# three take the same -b/-B/-r options (see aimage.h).
simpleprogram("aout2bin", srcs=["./aout2bin.c", "./aimage.c", "./aimage.h"])
simpleprogram("aout2hex", srcs=["./aout2hex.c", "./aimage.c", "./aimage.h"])
simpleprogram("aout2uf2", srcs=["./aout2uf2.c", "./aimage.c", "./aimage.h"])

export(name="all", items=i)
