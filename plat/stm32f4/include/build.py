from build.ab import export
from build.ack import exportheaders, clibrary
from glob import glob

headers = sorted(glob("**/*.h", root_dir="plat/stm32f4/include", recursive=True))

clibrary(name="include", hdrs={k: f"./{k}" for k in headers})
export(name="all", items=exportheaders(".+include", prefix="$(PLATIND)/stm32f4/include"))
