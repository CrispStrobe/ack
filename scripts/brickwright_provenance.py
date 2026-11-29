"""Content-bound provenance for the fork's build and compile helpers."""

import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
from urllib.parse import urlsplit, urlunsplit


# The established consumer pin predates upstream's .gitignore. These are the
# upstream build's outputs, not compiler source inputs; disclose the exclusions
# in the source receipt rather than modifying the pinned checkout's files.
BUILD_PRODUCTS = (".obj", ".ninja_log", "compile_commands.json")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory_hash(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":"))
                          .encode("utf-8")).hexdigest()


def file_entry(root, relative, allow_symlink=False):
    path = root / relative
    entry = {"path": relative, "mode": stat.S_IMODE(path.lstat().st_mode)}
    if path.is_symlink():
        if not allow_symlink:
            raise ValueError("staged compiler contains a symlink: " + relative)
        entry.update(type="symlink", target=str(path.readlink()))
    elif path.is_file():
        entry.update(type="file", bytes=path.stat().st_size, sha256=sha256(path))
    else:
        raise ValueError("unsupported file in provenance inventory: " + relative)
    return entry


def staged_inventory(staging):
    files = []
    for path in sorted(staging.rglob("*")):
        relative = path.relative_to(staging).as_posix()
        if relative == "share/ack/brickwright-build.json":
            continue  # The receipt cannot include its own digest.
        if path.is_symlink() or path.is_file():
            files.append(file_entry(staging, relative))
        elif not path.is_dir():
            raise ValueError("unsupported staged filesystem object: " + relative)
    return {"sha256": inventory_hash(files), "fileCount": len(files), "files": files}


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def source_metadata(root, selected_paths=None, excluded_paths=()):
    raw_origin = git(root, "remote", "get-url", "origin")
    if "://" in raw_origin:
        parts = urlsplit(raw_origin)
        host = parts.hostname or ""
        if parts.port:
            host += ":" + str(parts.port)
        origin = urlunsplit((parts.scheme, host, parts.path, "", ""))
    else:
        origin = re.sub(r"^[^/@]+@([^:]+):", r"https://\1/", raw_origin)
    origin = origin.removesuffix(".git")
    pathspec = ["--", "."] + [":(top,exclude)" + path for path in excluded_paths]
    paths = selected_paths
    if paths is None:
        paths = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z",
                    *pathspec).split("\0")
    files = []
    for relative in sorted(set(paths) - {""}):
        path = root / relative
        if not path.exists() and not path.is_symlink():
            files.append({"path": relative, "type": "missing"})
        else:
            files.append(file_entry(root, relative, allow_symlink=True))
    status = git(root, "status", "--porcelain", "--untracked-files=all", *pathspec)
    return {"repository": origin, "revision": git(root, "rev-parse", "HEAD"),
            "dirty": bool(status), "changedPaths": status.splitlines(),
            "files": files, "sha256": inventory_hash(files),
            "excludedPaths": list(excluded_paths)}
