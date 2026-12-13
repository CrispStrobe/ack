#!/usr/bin/env python3
"""Replay native ACK compile commands to check the EGO inliner and cpp.ansi."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile


DIRECTORIES = (Path("util/ego/il"), Path("lang/cem/cpp.ansi"))
INLINER = Path("util/ego/il/il3_subst.c")
WARNINGS = {
    "gcc": ["-O2", "-Werror=uninitialized", "-Werror=maybe-uninitialized"],
    "clang": ["-O2", "-Werror=uninitialized", "-Werror=sometimes-uninitialized"],
}
ANALYSIS = {"gcc": ["-O0", "-fanalyzer", "-Werror=analyzer-use-of-uninitialized-value"]}


def load_commands(database):
    # Only hand-written translation units. Do not silently lose coverage when
    # the source list or the build generator changes.
    sources = set()
    for root in DIRECTORIES:
        files = list(root.glob("*.c"))
        if not files:
            raise ValueError(f"No C files found in {root}")
        sources.update(map(str, files))
    commands = {}
    for entry in json.loads(database.read_text()):
        source = entry["file"]
        if source not in sources:
            continue
        args = shlex.split(entry["command"])
        if (source in commands or Path(entry["directory"]).resolve() != Path.cwd()
                or "-c" not in args or "-o" not in args or source not in args):
            raise ValueError(f"Ambiguous, foreign or unsupported compile command for {source}")
        args[args.index("-o") + 1] = os.devnull
        commands[source] = args[1:]
    missing = sources - commands.keys()
    if missing or str(INLINER) not in commands:
        raise ValueError(f"Missing native compile commands for {sorted(missing)}")
    return commands


def check(compiler, flags, args, source, directory, control=False):
    cmd = [compiler, *args, *flags, "-fdiagnostics-color=never"]
    run = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, timeout=120, env=dict(os.environ, LC_ALL="C"))
    log = directory / ("control" if control else "source") / (str(source) + ".log")
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(shlex.join(cmd) + "\n" + run.stdout)
    if control:
        # A missing header, tool crash or unrelated error is not proof.
        expected = ("analyzer-use-of-uninitialized-value" if "-fanalyzer" in flags
                    else "(?:maybe-|sometimes-)?uninitialized")
        ok = run.returncode > 0 and re.search(
            rf"error: .*\blab\b.*\[(?:-Werror,)?-W(?:error=)?{expected}\]", run.stdout)
    else:
        ok = run.returncode == 0
    if not ok:
        print(f"FAILED {log}\n{run.stdout}")
    return bool(ok)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analyze", action="store_true", help="run GCC's static analyzer instead")
    parser.add_argument("--database", type=Path, default=Path(".obj/compile_commands.json"))
    parser.add_argument("--output", type=Path, default=Path(".obj/host-diagnostics"))
    args = parser.parse_args()
    commands = load_commands(args.database)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    root = args.output / revision / ("analysis" if args.analyze else "warnings")
    root.mkdir(parents=True, exist_ok=True)
    summary = {"revision": revision, "sources": {
        name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in sorted(commands)
    }, "compilers": {}}
    # Recreate the HP-1 defect in a private copy. Keep generated headers,
    # feature defines and include paths identical to the verified build.
    original = INLINER.read_text()
    if original.count("lab = NULL;") != 1:
        raise ValueError("Cannot construct the HP-1 regression control")
    with tempfile.TemporaryDirectory() as tmp:
        broken = Path(tmp) / INLINER.name
        broken.write_text(original.replace("lab = NULL;", "lab;"))
        control_args = commands[str(INLINER)].copy()
        control_args[control_args.index(str(INLINER))] = str(broken)
        for cc, flags in (ANALYSIS if args.analyze else WARNINGS).items():
            version = subprocess.check_output([cc, "--version"], text=True).splitlines()[0]
            print(version, *flags, flush=True)
            result = {"version": version, "flags": flags, "failed": []}
            summary["compilers"][cc] = result
            for source, command in sorted(commands.items()):
                if not check(cc, flags, command, source, root / cc):
                    result["failed"].append(source)
            result["controlRejected"] = check(cc, flags, control_args, INLINER, root / cc, True)
            print(f"{cc}: {len(commands)} files, {len(result['failed'])} failures, "
                  f"rejected uninitialized label = {result['controlRejected']}")
    (root / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    if any(r["failed"] or not r["controlRejected"] for r in summary["compilers"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
