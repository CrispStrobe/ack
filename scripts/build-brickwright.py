#!/usr/bin/env python3
"""Build only the DOS86 and CP/M toolchains without editing tracked sources."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from brickwright_provenance import BUILD_PRODUCTS, sha256, source_metadata, staged_inventory


def platform_arguments(source, build, parser):
    """Arguments of make for the two platforms. The Makefile of the consumer pin
    refuses PLATS on the command line: such a source gets a copy to use."""
    makefile = (source / "Makefile").read_text()
    if "Don't set PLATS on the command line" not in makefile:
        return ["PLATS=msdos86 cpm"]
    makefile, count = re.subn(r"^PLATS = all$", "PLATS = msdos86 cpm", makefile,
                              flags=re.MULTILINE)
    if count != 1:
        parser.error("upstream PLATS configuration changed; review before building")
    (build / "Makefile").write_text(makefile)
    return ["-f", ".obj/brickwright/Makefile"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1],
                        help="ACK checkout, including a checkout of the consumer pin")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()
    source = args.source.resolve()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", str(source)):
        parser.error("the upstream build requires a source path without spaces/metacharacters")
    if os.name == "nt":
        parser.error("the upstream CP/M build is not supported on Windows")
    lua = shutil.which("lua") or shutil.which("lua5.3") or shutil.which("lua5.4")
    missing = [name for name in ("make", "ninja", "cc", "flex", "bison", "m4", "pkg-config")
               if not shutil.which(name)]
    if not lua:
        missing.append("lua (or lua5.3/lua5.4)")
    if missing:
        parser.error("missing build dependencies: " + ", ".join(missing))
    build = source / ".obj" / "brickwright"
    build.mkdir(parents=True, exist_ok=True)
    staging = build / "staging"
    receipt_path = staging / "share" / "ack" / "brickwright-build.json"
    receipt_path.unlink(missing_ok=True)
    # PREFIX must name staging: the installed driver locates its other tools here.
    command = ["make"] + platform_arguments(source, build, parser) + ["OBJ=.obj/brickwright",
               "DEFAULT_PLATFORM=msdos86", "PREFIX=" + str(staging), "LUA=" + lua,
               "PYTHON=" + sys.executable, "NINJA=ninja -j" + str(args.jobs), "+compiler"]
    # Preserve the host temporary-directory policy. In particular, do not point
    # TMP into this checkout: upstream bubblewrap hides it behind a rule sandbox.
    source_before = source_metadata(source, excluded_paths=BUILD_PRODUCTS)
    subprocess.run(command, cwd=source, check=True)
    ack = staging / "bin" / "ack"
    if not ack.is_file():
        raise RuntimeError("build returned success without staging/bin/ack")
    source_state = source_metadata(source, excluded_paths=BUILD_PRODUCTS)
    if (source_before["revision"], source_before["sha256"]) != (source_state["revision"], source_state["sha256"]):
        raise RuntimeError("compiler source changed during the build; rebuild before recording provenance")
    receipt = {
        "schemaVersion": 1,
        "repository": source_state["repository"],
        "revision": source_state["revision"],
        "dirty": source_state["dirty"],
        "changedPaths": source_state["changedPaths"],
        "sourceTreeSha256": source_state["sha256"],
        "sourceFileCount": len(source_state["files"]),
        "sourceExcludedPaths": source_state["excludedPaths"],
        "platforms": ["msdos86", "cpm"],
        "command": command,
        "ackSha256": sha256(ack),
        "toolchain": staged_inventory(staging),
    }
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    print("Built compiler: " + str(ack))
    print("Build provenance: " + str(receipt_path))


if __name__ == "__main__":
    main()
