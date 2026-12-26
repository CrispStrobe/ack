from build.ab import export, simplerule
from build.c import cprogram, cfile
from build.yacc import bison
from glob import glob

# Keep the historical token numbers: the scanner includes tokdefs.h, while
# Bison gets the same declarations from the assembled grammar.
simplerule(
    name="tokens",
    ins=["./mk_tokdefs", "./tokens"],
    outs=["=tokdefs.h"],
    commands=["sh $[ins[0]] < $[ins[1]] > $[outs]"],
)

simplerule(
    name="grammar-input",
    ins=[".+tokens", "./gram.head", "./gram.dcl", "./gram.expr", "./gram.exec", "./gram.io"],
    outs=["=gram.y"],
    commands=[
        "sed 's/^#define/%token/' $[ins[0]] > $[outs]",
        "cat $[ins[1]] $[ins[2]] $[ins[3]] $[ins[4]] $[ins[5]] >> $[outs]",
    ],
)

bison(name="grammar", src=".+grammar-input", stem="gram")

# The bundled f2c is K&R-era code. Limit the compatibility dialect to this
# historical frontend; never build its old replacement malloc implementation.
sources = [
    "main", "init", "lex", "proc", "equiv", "data", "format", "expr",
    "exec", "intr", "io", "misc", "error", "mem", "names", "output",
    "p1output", "pread", "put", "putpcc", "vax", "formatdata",
    "parse_args", "niceprintf", "cds", "sysdep", "version",
]


def frontend_file(**kwargs):
    if kwargs["srcs"][0].endswith("/error.c"):
        kwargs["cflags"] = [flag for flag in kwargs["cflags"]
                            if not flag.startswith("-Wno-error=") or flag.endswith("strict-prototypes")]
        kwargs["cflags"].append("-Werror=implicit-int")
    return cfile(**kwargs)


cprogram(
    name="f2c",
    cfilerule=frontend_file,
    srcs=([f"./{s}.c" for s in sources] + sorted(glob("lang/fortran/comp/*.h"))
          + [".+tokens", ".+grammar"]),
    deps=["modules/src/system", "modules/src/string"],
    cflags=[
        "-std=gnu89", "-Wno-error=implicit-function-declaration",
        "-Wno-error=implicit-int", "-Wno-error=strict-prototypes",
        "-Wno-error=return-type",
    ],
)

export(
    name="all",
    items={
        "$(PLATDEP)/f2c$(EXT)": ".+f2c",
        "$(PLATIND)/include/ansi/f2c.h": "./f2c.h",
        "$(PLATIND)/doc/fortran/f2c-Notice": "./Notice",
        "$(PLATIND)/doc/fortran/libF77-Notice": "lang/fortran/lib/libF77/Notice",
        "$(PLATIND)/doc/fortran/libI77-Notice": "lang/fortran/lib/libI77/Notice",
        "$(PLATIND)/doc/fortran/README.md": "lang/fortran/README.md",
    },
)
