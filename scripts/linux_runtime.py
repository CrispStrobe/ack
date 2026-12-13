#!/usr/bin/env python3
"""Record Linux SDK dependencies at build time and check a trusted installation."""

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys


HOST = "linux-x86_64"
LOADER = "/lib64/ld-linux-x86-64.so.2"
CHECKER = "bin/ack-check-runtime"
# Keep published Linux SDKs within the qualified 0.1 runtime requirements.
# This is a package policy, not a claim that every distribution is supported.
RELEASE_MAX_GLIBC = "2.34"
RELEASE_LIBCONFIG = "libconfig.so.9"


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def tools(root):
    # share/ack/examples contains executable guest images, including ELF.
    for directory in ("bin", "lib/ack"):
        for path in sorted((root / directory).rglob("*")):
            if not path.is_file():
                continue
            name = path.relative_to(root).as_posix()
            if name == CHECKER:
                continue
            with path.open("rb") as stream:
                header = stream.read(20)
            if not header.startswith(b"\x7fELF"):
                if name == "bin/ack" or (path.stat().st_mode & 0o111 and not header.startswith(b"#!")):
                    raise ValueError(f"{name}: expected an ELF executable")
                continue
            # ELFCLASS64, ELFDATA2LSB, ET_EXEC or ET_DYN, EM_X86_64.
            if (header[4:6] != b"\x02\x01" or header[16:18] not in (b"\x02\0", b"\x03\0")
                    or header[18:20] != b"\x3e\0"):
                raise ValueError(f"{name}: expected an x86-64 Linux executable")
            if not path.stat().st_mode & 0o111:
                raise ValueError(f"{name}: missing execute permission")
            yield name


def inventory(root):
    """Inspect the actual staged host programs. Only packaging needs readelf."""
    names = list(tools(root))
    if "bin/ack" not in names:
        raise ValueError("missing bin/ack")
    libraries = {}
    static = []
    versions = set()
    for name in names:
        details = subprocess.check_output(
            ["readelf", "-W", "-l", "-d", "-V", root / name],
            env=dict(os.environ, LC_ALL="C"), text=True, timeout=15)
        needed = re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", details)
        if not needed and "(NEEDED)" not in details and "INTERP" not in details:
            static.append(name)
            continue
        if re.findall(r"Requesting program interpreter: ([^\]]+)\]", details) != [LOADER]:
            raise ValueError(f"{name}: expected the Linux x86-64 loader {LOADER}")
        if not needed:
            raise ValueError(f"{name}: could not determine shared library requirements")
        for soname in sorted(set(needed)):
            libraries.setdefault(soname, []).append(name)
        versions.update(re.findall(r"Name: GLIBC_([0-9]+(?:\.[0-9]+)+)\b", details))
    if libraries and not versions:
        raise ValueError("could not determine glibc symbol requirements")
    highest = max(versions, key=lambda version: tuple(map(int, version.split("."))), default=None)
    return {"tools": names, "staticTools": static, "interpreter": LOADER if libraries else None,
            "libraries": libraries, "highestGlibcSymbol": "GLIBC_" + highest if highest else None,
            "sha256": {name: digest(root / name) for name in names}}


def check_release_baseline(requirements):
    """Reject a release build whose actual ELF dependencies raised the floor."""
    failures = []
    version = requirements["highestGlibcSymbol"]
    if version is not None:
        match = re.fullmatch(r"GLIBC_([0-9]+(?:\.[0-9]+)+)", version)
        if match is None:
            raise ValueError("invalid required glibc symbol version")
        if tuple(map(int, match[1].split("."))) > tuple(map(int, RELEASE_MAX_GLIBC.split("."))):
            failures.append(f"requires {version}; release maximum is GLIBC_{RELEASE_MAX_GLIBC}")
    elif requirements["libraries"]:
        raise ValueError("missing required glibc symbol version")
    for library in requirements["libraries"]:
        if library.startswith("libconfig.so") and library != RELEASE_LIBCONFIG:
            failures.append(f"requires {library}; release libconfig is {RELEASE_LIBCONFIG}")
    if failures:
        raise ValueError("Linux release runtime baseline exceeded: " + "; ".join(failures))


def check(root):
    source = json.loads((root / "SOURCE.json").read_bytes())
    if (source["host"] != HOST or platform.system() != "Linux" or platform.machine() != "x86_64"):
        raise ValueError("requires a Linux x86-64 SDK on a Linux x86-64 host")
    requirements = source["linuxRuntime"]
    names = list(tools(root))
    if not names or "bin/ack" not in names or names != requirements["tools"]:
        missing = sorted(set(requirements["tools"]) - set(names))
        raise ValueError("SDK tool inventory differs from SOURCE.json" +
                         (" (missing " + ", ".join(missing) + ")" if missing else ""))
    # The driver alone can start even when a later optimizer pass cannot.
    # Use the system loader to resolve transitive dependencies and versions.
    failures = []
    for name in names:
        if digest(root / name) != requirements["sha256"][name]:
            raise ValueError(f"{name}: tool bytes differ from SOURCE.json")
        if not os.access(root / name, os.X_OK):
            raise ValueError(f"{name}: current user cannot execute this tool")
        if name in requirements["staticTools"]:
            continue
        result = subprocess.run([LOADER, "--list", root / name], timeout=10,
                                capture_output=True, text=True, env=dict(os.environ, LC_ALL="C"))
        if (result.returncode or re.search(r"=> not found\s*$", result.stdout, re.MULTILINE)
                or re.search(r"version .+ not found \(required by ", result.stderr)):
            failures.append(f"{name}: {(result.stderr or result.stdout).strip()}")
    if failures:
        raise ValueError(f"{len(failures)} of {len(names)} tools failed the loader check\n"
                         + "\n".join(failures))
    print(f"Linux runtime check passed for {len(names)} SDK tools")


if __name__ == "__main__":
    try:
        check(Path(__file__).resolve().parents[1])
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"ACK runtime check failed: {error}")
