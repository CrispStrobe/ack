from build.c import clibrary
from mach.strict import strict

clibrary(
    name="data",
    srcs=[
        "./array.c",
        "./astring.c",
        "./warnings.c",
        "./imap.c",
        "./pmap.c",
        "./smap.c",
        "./stringlist.c",
    ],
    hdrs={
        k: f"./{k}"
        for k in [
            "./array.h",
            "./astring.h",
            "./warnings.h",
            "./imap.h",
            "./pmap.h",
            "./smap.h",
            "./stringlist.h",
        ]
    },
    cflags=strict("-Wno-unused-parameter"),
)
