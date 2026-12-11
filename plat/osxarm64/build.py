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
    sources["puts"] = "./puts.c"
    for routine, source in sources.items():
        simplerule(
            name=routine,
            ins=[source],
            outs=[f"={routine}.o"],
            deps=tool_deps,
            commands=["ACKDIR=$(INSDIR) $(INSDIR)/bin/ack -mosxarm64 -c.o -o $[outs[0]] $[ins[0]]"],
        )
        runtime[f"$(PLATIND)/osxarm64/libc/{routine}.o"] = f".+{routine}"
export(name="all", items=runtime, deps=tool_deps)
