import platform

from build.ab import export, simplerule

export(
    name="tools",
    items={
        "$(PLATDEP)/osxarm64/mcg$(EXT)": "mach/aarch64+mcg",
        "$(PLATIND)/descr/osxarm64": "./descr",
        "$(PLATIND)/osxarm64/darwin.py": "./darwin.py",
        "$(PLATIND)/osxarm64/start-darwin.S": "./start-darwin.S",
        "$(PLATIND)/osxarm64/write-darwin.S": "./write-darwin.S",
        "$(PLATIND)/osxarm64/read-darwin.S": "./read-darwin.S",
    },
)

tool_deps = [".+tools", "util/ack+all", "plat/osxarm64/include+all",
             "lang/cem/libcc.ansi/headers+all", "lang/cem/cpp.ansi+all",
             "lang/cem/cemcom.ansi+all", "util/opt+all"]

# Other hosts can stage the backend, but do not have the Apple assembler.
runtime = {}
if platform.system() == "Darwin":
    sources = {routine: f"lang/cem/libcc.ansi/core/string/{routine}.c"
               for routine in ("strlen", "memcpy", "memmove", "memcmp")}
    sources.update({routine: f"lang/cem/libcc.ansi/core/stdio/{routine}.c"
                    for routine in ("puts", "fputc", "fputs", "ferror", "clearerr",
                                    "fgetc", "getchar", "feof", "fgets", "fread", "fwrite")})
    sources.update({routine: f"lang/cem/libcc.ansi/sys/stdio/{routine}.c"
                    for routine in ("stdout", "stderr", "flushbuf", "stdin", "fillbuf")})
    sources.update({routine: f"lang/cem/libcc.ansi/core/printf/{routine}.c"
                    for routine in ("printf", "fprintf", "vfprintf", "vfputc", "doprnt")})
    for routine, source in sources.items():
        shim = routine in ("flushbuf", "fillbuf")
        flags = "-Iplat/osxarm64/stdio-shim" if shim else ""
        simplerule(
            name=routine,
            ins=[source],
            outs=[f"={routine}.o"],
            deps=tool_deps + (["./stdio-shim/unistd.h"] if shim else []) + (
                ["lang/cem/libcc.ansi/core/printf/doprnt.h"]
                if routine in ("printf", "vfprintf", "vfputc", "doprnt") else []),
            commands=[f"ACKDIR=$(INSDIR) $(INSDIR)/bin/ack -mosxarm64 {flags} -c.o -o $[outs[0]] $[ins[0]]"],
        )
        runtime[f"$(PLATIND)/osxarm64/libc/{routine}.o"] = f".+{routine}"
export(name="all", items=runtime, deps=tool_deps)
