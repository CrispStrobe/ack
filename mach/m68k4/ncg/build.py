from build.c import clibrary

# The m68k4 code generator is the m68020 table preprocessed in 68000 mode
# (TBL68000, WORD_SIZE=4); it also uses the m68020 machine-dependent
# routines in mach.c/mach.h, which contain the corresponding conditionals.
# The table itself is selected by plat/linux68000/build.py through
# build_ncg(..., table="mach/m68020/ncg/table").
clibrary(
    name="ncg",
    hdrs={
        "mach.h": "mach/m68020/ncg/mach.h",
        "mach.c": "mach/m68020/ncg/mach.c",
        "instrmacs.h": "mach/m68020/ncg/instrmacs.h",
    },
)
