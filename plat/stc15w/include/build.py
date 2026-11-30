from build.ab import export
from build.c import clibrary
from build.ack import exportheaders
from glob import glob

headers = glob("**/*.h", root_dir="plat/stc15w/include", recursive=True)

# <i51code.h> is shared by the i51 platforms (mach/i51/include).
clibrary(
    name="include",
    hdrs={k: f"./{k}" for k in headers} | {"i51code.h": "mach/i51/include/i51code.h"},
)
export(
    name="all",
    items=exportheaders(".+include", prefix="$(PLATIND)/stc15w/include"),
)
