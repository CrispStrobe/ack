from build.ab import export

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

# Experimental subset, using Apple host tools. No full ACK libc yet.
export(name="all", deps=[".+tools", "util/ack+all", "plat/osxarm64/include+all",
                         "lang/cem/libcc.ansi/headers+all", "lang/cem/cpp.ansi+all",
                         "lang/cem/cemcom.ansi+all", "util/opt+all"])
