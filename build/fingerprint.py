"""Fingerprint build definitions by path and content, independent of ls and mtime."""
import hashlib
import os
from pathlib import Path
import sys


def fingerprint(obj):
    digest = hashlib.sha256()
    obj = Path(obj).absolute()
    for root, dirs, files in os.walk("."):
        path = Path(root)
        dirs[:] = sorted(d for d in dirs if d not in (".git", ".obj", "__pycache__", "node_modules")
                         and (path / d).absolute() != obj)
        for name in sorted(files):
            source = path / name
            if (name == "build.py" or
                    (path in (Path("build"), Path("mach")) and name.endswith(".py")) or
                    str(source) in ("config.py", "lang/a68s/runtime.py",
                                    "lang/a68s/models.py", "lang/a68s/liba68s/Makefile")):
                digest.update(os.fsencode(source) + b"\0")
                digest.update(hashlib.sha256(source.read_bytes()).digest())
    return digest.hexdigest()


if __name__ == "__main__":
    print(fingerprint(sys.argv[1]))
