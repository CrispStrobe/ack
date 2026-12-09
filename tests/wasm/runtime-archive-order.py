"""Check that runtime archive recipes ignore filesystem enumeration order."""
from glob import glob
from pathlib import Path
import os
import runpy
import sys
from types import ModuleType
from unittest.mock import patch

root = Path(__file__).resolve().parents[2]
os.chdir(root)
build = ModuleType("build")
build.__path__ = [str(root / "build")]
build.PLATS = {"test"}
ack = ModuleType("build.ack")
ab = ModuleType("build.ab")
ab.simplerule = lambda **_: None
c = ModuleType("build.c")
c.clibrary = lambda **_: None


def archive_sources(recipe, discover):
    sources = []
    ack.ackclibrary = lambda *, srcs, **_: sources.extend(srcs)
    with patch.dict(sys.modules, {"build": build, "build.ack": ack, "build.ab": ab, "build.c": c}):
        from build import archive
        with patch.object(archive, "filesystem_glob", side_effect=discover), patch("glob.glob", side_effect=discover):
            runpy.run_path(str(recipe))
    return sources


def discover_sources(pattern, *, reverse=False):
    sources = glob(pattern)
    if len(sources) == 1:
        # A one-file group still needs two names to exercise ordering. The
        # stubbed archive rule records paths and never reads their contents.
        source = Path(sources[0])
        sources.append(str(source.with_stem(f"{source.stem}-order-probe")))
    return sorted(sources, reverse=reverse)


recipes = [*root.glob("plat/*/libsys/build.py"), *root.glob("mach/*/libem/build.py")]
recipes = sorted(recipe for recipe in recipes if "glob(" in recipe.read_text())
assert recipes, "No ordered runtime archive recipes found"
for recipe in recipes:
    forward = archive_sources(recipe, discover_sources)
    backward = archive_sources(recipe, lambda pattern: discover_sources(pattern, reverse=True))
    assert len(forward) > 1, recipe
    assert forward == backward, recipe
print(f"{len(recipes)} runtime archive recipes preserve source order across reversed directory listings")
