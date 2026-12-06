from build.ab import export
from build.ack import exportheaders, clibrary

# Linux/m68k uses the same struct stat layout on a 68000 as on a 68020.
clibrary(
    name="include",
    hdrs={
        "sys/stat.h": "plat/linux68k/include/sys/stat.h",
    },
    deps=["plat/linux/include"],
)

export(
    name="all",
    items=exportheaders(".+include", prefix="$(PLATIND)/linux68000/include"),
)
