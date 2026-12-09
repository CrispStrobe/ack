from build.ab import export
from build.c import cprogram

i = {}


def simpleprogram(name, srcs=None):
    p = cprogram(
        name=name,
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
simpleprogram("astrip")
# The image writers share the a.out section/symbol reader in aimage.c and all
# three take the same -b/-B/-r options (see aimage.h).
for writer in ("aout2bin", "aout2hex", "aout2uf2"):
    simpleprogram(writer, srcs=[f"./{writer}.c", "./aimage.c", "./aimage.h"])

export(name="all", items=i)
