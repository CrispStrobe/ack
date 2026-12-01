#!/usr/bin/env python3
"""Build real Occam adapters and qualify links where no OS runner is available.

The copied staging inventory, source bytes, commands, diagnostics and final
images are recorded. A link is never recorded as target execution.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = {"osx386": "darwin.c", "osxppc": "darwin.c", "minix68k": "em.c",
            "pdpv7": "adapters/pdpv7.c",
            "rpi": "adapters/rpi.c", "msdos86": "adapters/dos.c",
            "msdos386": "adapters/dos.c"}
FIXTURES = ["tests/occam/" + name + ".ocm" for name in
            ("hello", "channels", "integers", "arrays", "byte-width", "files",
             "alt-input", "terminal", "bounds", "deadlock")]
FIXTURES += ["lang/occam/test/" + name + ".ocm" for name in
             ("copy", "use_prnt", "matmul", "xxtoy")]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(directory):
    return {str(p.relative_to(directory)): sha(p)
            for p in sorted(directory.rglob("*")) if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--target", choices=ADAPTERS, action="append")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--installed-only", action="store_true", help="qualify the existing installed archives without rebuilding or replacing them")
    args = parser.parse_args()
    source_staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    staging = source_staging if args.installed_only else output / "staging"
    if output == source_staging or output.is_relative_to(source_staging):
        parser.error("output must be outside the installed compiler")
    original_inventory = inventory(source_staging)
    if not args.installed_only:
        if staging.exists():
            parser.error("output staging already exists; use a fresh output directory")
        shutil.copytree(source_staging, staging)
        if inventory(staging) != original_inventory:
            raise RuntimeError("staging copy differs from its input inventory")
    targets = args.target or list(ADAPTERS)
    sources = sorted((ROOT / "lang/occam/lib").glob("*.c"))
    sources = [p for p in sources if p.name not in ("linux.c", "em.c", "darwin.c")]
    sources += [ROOT / "lang/occam/lib" / name for name in ("misc.e", "par_misc.e")]
    inputs = sources + [ROOT / "lang/occam/lib" / ADAPTERS[t] for t in targets]
    inputs += list((ROOT / "h").glob("ocm_*.h"))
    inputs += [ROOT / "lang/occam/lib/unixio.h", Path(__file__).resolve()]
    inputs += [ROOT / fixture for fixture in FIXTURES]
    inputs += [p for p in (ROOT / "lang/occam/headers").rglob("*") if p.is_file()]
    inputs += [ROOT / "lang/occam/lib/build.py", ROOT / "plat/build.py"]
    inputs += [ROOT / "plat/osx/include/ack/fcntl.h"]
    inputs += [ROOT / f"plat/{t}/libsys/fcntl.s" for t in targets if t.startswith("osx")]
    if "rpi" in targets:
        inputs += [ROOT / "plat/rpi/libsys/libsys.h", ROOT / "plat/rpi/include/termios.h",
                   ROOT / "plat/rpi/libsys/read.c"]
    dos_targets = [t for t in targets if t.startswith("msdos")]
    if dos_targets:
        inputs += [ROOT / "plat/msdos/libsys/libsys.h", ROOT / "lang/occam/lib/adapters/dos.h"]
        inputs += [ROOT / "plat/msdos/libsys" / (name + ".c") for name in ("open", "write")]
        inputs += [ROOT / "lang/occam/lib/adapters" / ("dos" + t[5:] + ".s")
                   for t in dos_targets]
    report = {"schemaVersion": 1, "status": "running",
              "scope": "Compile/link qualification only; no target OS or physical hardware execution",
              "installedOnly": args.installed_only,
              "sourceRevision": subprocess.check_output(
                  ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "sourceSha256": {str(p.relative_to(ROOT)): sha(p) for p in inputs},
              "inputStagingSha256": original_inventory,
              "builds": [], "archives": [], "cells": []}
    env = dict(os.environ, ACKDIR=str(staging))
    ack, aal = staging / "bin/ack", staging / "bin/aal"
    if not args.installed_only:
        shutil.copyfile(ROOT / "plat/osx/include/ack/fcntl.h",
                        staging / "share/ack/osx/include/ack/fcntl.h")

    def command(argv, cwd):
        record = {"command": [str(a) for a in argv]}
        try:
            result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=60)
            record.update(exitCode=result.returncode, timedOut=False,
                          stdoutHex=result.stdout.hex(), stderrHex=result.stderr.hex())
        except subprocess.TimeoutExpired as error:
            record.update(exitCode=None, timedOut=True,
                          stdoutHex=(error.stdout or b"").hex(),
                          stderrHex=(error.stderr or b"").hex())
        return record

    failed = False
    try:
        for target in targets:
            directory = output / target
            directory.mkdir(exist_ok=True)
            if not args.installed_only:
                target_sources = sources + [ROOT / "lang/occam/lib" / ADAPTERS[target]]
                if target.startswith("msdos"):
                    target_sources += [ROOT / "lang/occam/lib/adapters" / ("dos" + target[5:] + ".s")]

                def compile_source(source):
                    obj = directory / (source.name + ".o")
                    compiled = command([ack, "-m" + target, "-O0", "-c", "-I" + str(ROOT / "h"),
                        "-I" + str(ROOT / "lang/occam/lib"),
                        "-I" + str(ROOT / "plat" / target / "libsys"),
                        "-I" + str(ROOT / "plat/msdos/libsys"),
                        "-o", obj, source], directory)
                    return obj, {"target": target, "source": str(source.relative_to(ROOT)),
                                 "compile": compiled, "passed": compiled["exitCode"] == 0}

                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    compiled = list(pool.map(compile_source, target_sources))
                report["builds"].extend(row for _, row in compiled)
                if not all(row["passed"] for _, row in compiled):
                    failed = True
                    continue
                archive = staging / "share/ack" / target / "liboccam.a"
                archive.unlink(missing_ok=True)
                archived = command([aal, "qc", archive, *[obj for obj, _ in compiled]], directory)
                report["archives"].append(archived)
                if archived["exitCode"]:
                    raise RuntimeError("cannot archive Occam runtime: " + str(archived))
                if target.startswith("msdos"):
                    for name in ("open", "write"):
                        source = ROOT / "plat/msdos/libsys" / (name + ".c")
                        obj, row = compile_source(source)
                        report["builds"].append(row)
                        if not row["passed"]:
                            raise RuntimeError("cannot compile corrected DOS file routine: " + name)
                        replacement = directory / (name + ".o")
                        shutil.copyfile(obj, replacement)
                        archive = staging / "share/ack" / target / "libsys.a"
                        added = command([aal, "r", archive, replacement], directory)
                        report["archives"].append(added)
                        if added["exitCode"]:
                            raise RuntimeError("cannot replace DOS file routine: " + name)
                if target.startswith("osx"):
                    source = ROOT / f"plat/{target}/libsys/fcntl.s"
                    obj, row = compile_source(source)
                    report["builds"].append(row)
                    if not row["passed"]:
                        failed = True
                        continue
                    added = command([aal, "r", staging / "share/ack" / target / "libsys.a", obj], directory)
                    report["archives"].append(added)
                    if added["exitCode"]:
                        raise RuntimeError("cannot add real fcntl syscall wrapper: " + str(added))
                if target == "rpi":
                    # Preserve the input staging while qualifying the corrected
                    # target UART translation alongside its new channel adapter.
                    source = ROOT / "plat/rpi/libsys/read.c"
                    obj, row = compile_source(source)
                    report["builds"].append(row)
                    if not row["passed"]:
                        failed = True
                        continue
                    # Archive replacement matches member basenames. Adding
                    # read.c.o would leave the original read.o selected first.
                    replacement = directory / "read.o"
                    shutil.copyfile(obj, replacement)
                    archive = staging / "share/ack" / target / "libsys.a"
                    added = command([aal, "r", archive, replacement], directory)
                    report["archives"].append(added)
                    if added["exitCode"]:
                        raise RuntimeError("cannot add corrected RPI read routine: " + str(added))
                    members = command([aal, "t", archive], directory)
                    report["archives"].append(members)
                    names = bytes.fromhex(members["stdoutHex"]).decode().splitlines()
                    if members["exitCode"] or names.count("read.o") != 1 or "read.c.o" in names:
                        raise RuntimeError("RPI read archive replacement is ambiguous")
            for fixture in FIXTURES:
                source = ROOT / fixture
                for opt in (0, 1):
                    image = directory / (source.stem + "-O" + str(opt) + ".bin")
                    image.unlink(missing_ok=True)
                    compiled = command([ack, "-m" + target, "-O" + str(opt),
                                        "-o", image, source], directory)
                    row = {"target": target, "fixture": fixture, "optimization": opt,
                           "compile": compiled, "execution": "not-run:no-OS-runner",
                           "passed": compiled["exitCode"] == 0 and image.is_file()}
                    if row["passed"]:
                        row.update(artifactBytes=image.stat().st_size, artifactSha256=sha(image))
                    else:
                        failed = True
                    report["cells"].append(row)
                    print(target, source.stem, "O" + str(opt), "linked" if row["passed"] else "FAILED")
    except BaseException:
        failed = True
        raise
    finally:
        if inventory(source_staging) != original_inventory:
            report["error"] = "input staging changed during qualification"
            failed = True
        if report["sourceSha256"] != {str(p.relative_to(ROOT)): sha(p) for p in inputs}:
            report["error"] = "source inputs changed during qualification"
            failed = True
        report["status"] = "failed" if failed else "passed"
        report["outputStagingSha256"] = inventory(staging)
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
