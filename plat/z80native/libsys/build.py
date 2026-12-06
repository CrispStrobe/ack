from build.ab import simplerule
from build.ack import ackclibrary

# Same trap entry points as plat/cpm: eoddz, eidivz, ... call .trp.
trap_calls = [
    "EARRAY",
    "EBADGTO",
    "EBADLAE",
    "EBADLIN",
    "EBADMON",
    "EBADPC",
    "EBADPTR",
    "ECASE",
    "ECONV",
    "EFDIVZ",
    "EFOVFL",
    "EFUND",
    "EFUNFL",
    "EHEAP",
    "EIDIVZ",
    "EILLINS",
    "EIOVFL",
    "EIUND",
    "EMEMFLT",
    "EODDZ",
    "ERANGE",
    "ESET",
    "ESTACK",
    "EUNIMPL",
]

generated = [
    simplerule(
        name=f"{t}",
        ins=["./make_trap.sh"],
        outs=[f"={t}.s"],
        commands=[f"$[ins[0]] {t.lower()} {t} > $[outs]"],
    )
    for t in trap_calls
]

ackclibrary(
    name="libsys",
    plat="z80native",
    srcs=generated
    + [
        "./bench_io.s",
        "./brk.c",
        "./close.c",
        "./creat.c",
        "./errno.s",
        "./getpid.c",
        "./_hol0.s",
        "./_inn2.s",
        "./isatty.c",
        "./kill.c",
        "./lseek.c",
        "./open.c",
        "./read.c",
        "./signal.c",
        "./_sys_rawread.s",
        "./_sys_rawwrite.s",
        "./time.c",
        "./_trap.s",
        "./write.c",
        "./write_em.s",
        "./asm.h",
        "./libsys.h",
    ],
    deps=["lang/cem/libcc.ansi/headers", "plat/z80native/include"],
)
