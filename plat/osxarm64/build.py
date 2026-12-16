import platform

from build.ab import export, simplerule

export(
    name="tools",
    items={
        "$(PLATDEP)/osxarm64/mcg$(EXT)": "mach/aarch64+mcg",
        "$(PLATIND)/descr/osxarm64": "./descr",
        "$(PLATIND)/osxarm64/darwin.py": "./darwin.py",
        "$(PLATIND)/osxarm64/start-darwin.S": "./start-darwin.S",
        "$(PLATIND)/osxarm64/exit-darwin.S": "./exit-darwin.S",
        "$(PLATIND)/osxarm64/write-darwin.S": "./write-darwin.S",
        "$(PLATIND)/osxarm64/read-darwin.S": "./read-darwin.S",
        "$(PLATIND)/osxarm64/file-darwin.S": "./file-darwin.S",
        "$(PLATIND)/osxarm64/heap-darwin.S": "./heap-darwin.S",
        "$(PLATIND)/osxarm64/seek-darwin.S": "./seek-darwin.S",
        "$(PLATIND)/osxarm64/file-host.c": "./file-host.c",
        "$(PLATIND)/osxarm64/open-flags.h": "./open-flags.h",
        "$(PLATIND)/osxarm64/float-darwin.S": "./float-darwin.S",
        "$(PLATIND)/osxarm64/float-host.c": "./float-host.c",
        "$(PLATIND)/osxarm64/doprnt.h": "lang/cem/libcc.ansi/core/printf/doprnt.h",
    },
)

tool_deps = [".+tools", "util/ack+all", "plat/osxarm64/include+all",
             "lang/cem/libcc.ansi/headers+all", "lang/cem/cpp.ansi+all",
             "lang/cem/cemcom.ansi+all", "util/opt+all"]

# Other hosts can stage the backend, but do not have the Apple assembler.
runtime = {}
if platform.system() == "Darwin":
    sources = {routine: f"lang/cem/libcc.ansi/core/string/{routine}.c"
               for routine in ("strlen", "memcpy", "memmove", "memcmp", "strncmp",
                               "strcasecmp", "strncasecmp", "memchr", "memset",
                               "strcat", "strchr", "strcmp", "strcpy", "strcspn", "strdup",
                               "strncat", "strncpy", "strpbrk", "strrchr", "strspn",
                               "strstr", "strtok", "strcoll", "strxfrm")}
    for family, routines in (("locale", ("setlocale", "localeconv")),
                             ("errno", ("strerror", "errlist", "perror"))):
        sources.update({name: f"lang/cem/libcc.ansi/core/{family}/{name}.c" for name in routines})
    sources["tolower"] = "lang/cem/libcc.ansi/core/ctype/tolower.c"
    sources["getenv"] = "lang/cem/libcc.ansi/core/stdlib/getenv.c"
    sources.update({routine: f"lang/cem/libcc.ansi/core/stdlib/{routine}.c"
                    for routine in ("qsort", "bsearch")})
    sources.update({routine: f"lang/cem/libcc.ansi/sys/exit/{routine}.c"
                    for routine in ("exit", "atexit")})
    sources.update({routine: f"lang/cem/libcc.ansi/core/stdio/{routine}.c"
                    for routine in ("puts", "fputc", "fputs", "ferror", "clearerr",
                                    "fgetc", "getchar", "feof", "fgets", "fread", "fwrite",
                                    "fgetpos", "fsetpos", "rewind")})
    sources.update({routine: f"lang/cem/libcc.ansi/sys/stdio/{routine}.c"
                    for routine in ("stdout", "stderr", "flushbuf", "stdin", "fillbuf",
                                    "fopen", "fclose", "fflush", "data", "fseek", "ftell",
                                    "ungetc", "setvbuf")})
    sources.update({routine: f"lang/cem/libcc.ansi/core/printf/{routine}.c"
                    for routine in ("printf", "fprintf", "vfprintf", "vfputc", "doprnt",
                                    "snprintf", "vsnprintf", "icompute")})
    sources.update({routine: f"lang/cem/libcc.ansi/core/scanf/{routine}.c"
                    for routine in ("scanf", "fscanf", "vfscanf", "sscanf", "doscan")})
    sources.update(strtol="lang/cem/libcc.ansi/core/stdlib/strtol.c",
                   float_format="./float-format.c", float_scan="./float-scan.c",
                   ctype_tab="lang/cem/libcc.ansi+ctype_tab", errno="./errno.c")
    for routine, source in sources.items():
        shim = routine in ("flushbuf", "fillbuf", "fopen", "fclose", "fflush", "fseek", "ftell", "exit")
        flags = "-Iplat/osxarm64/stdio-shim" if shim else ""
        if routine == "getenv":
            flags += " -Denviron=ack_environ"
        if routine == "fopen":
            flags += " -DACKCONF_WANT_POSIX_OPEN_FLAGS=1"
        if routine == "doscan":
            flags += " -DACK_DARWIN_DECIMAL_SCAN"
        if routine == "float_format":
            flags += " -Ilang/cem/libcc.ansi/core/printf"
        simplerule(
            name=routine,
            ins=[source],
            outs=[f"={routine}.o"],
            deps=tool_deps + (["./stdio-shim/unistd.h"] if shim else []) + (
                ["./stdio-shim/fcntl.h", "./open-flags.h"] if routine == "fopen" else []) + (
                ["lang/cem/libcc.ansi/sys/exit/atexits.h"] if routine in ("fflush", "exit", "atexit") else []) + (
                ["lang/cem/libcc.ansi/core/printf/doprnt.h"]
                if routine in ("printf", "vfprintf", "vfputc", "doprnt", "vsnprintf", "float_format") else []) + (
                ["lang/cem/libcc.ansi/core/scanf/doscan.h"]
                if routine in ("sscanf", "vfscanf", "doscan") else []),
            commands=[f"ACKDIR=$(INSDIR) $(INSDIR)/bin/ack -mosxarm64 {flags} -c.o -o $[outs[0]] $[ins[0]]"],
        )
        runtime[f"$(PLATIND)/osxarm64/libc/{routine}.o"] = f".+{routine}"
export(name="all", items=runtime, deps=tool_deps)
