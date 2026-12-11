from build.ab import export

export(
    name="tools",
    items={
        "$(PLATDEP)/osxarm64/mcg$(EXT)": "mach/aarch64+mcg",
        "$(PLATIND)/descr/osxarm64": "./descr",
    },
)

# Compile-to-assembly target only. The Darwin startup, libraries and linker
# are not installed yet; see tests/wide-model/w5/ROADMAP.md.
export(name="all", deps=[".+tools", "util/ack+all", "plat/osxarm64/include+all",
                         "lang/cem/libcc.ansi/headers+all", "lang/cem/cpp.ansi+all",
                         "lang/cem/cemcom.ansi+all", "util/opt+all"])
