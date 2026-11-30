#!/usr/bin/env python3
"""Prepare genuine EM 4/4 C/Pascal libraries and the restored Algol frontend.

This isolated probe adds no installed or advertised platform. It uses the
ordinary ACK tools with a private 4/4 descriptor, rebuilds every required
library from source, then links the actual nine-module Algol compiler as an
EM load image. Run that image with the full EM interpreter, not util/emvm.
"""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ackdir", type=Path, required=True)
    parser.add_argument("--frontend", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    args = parser.parse_args()
    for key in ("ackdir", "frontend", "workdir"):
        setattr(args, key, getattr(args, key).resolve())
    out = args.workdir
    out.mkdir(parents=True, exist_ok=True)
    staging = out / "staging"
    staged_share = staging / "share/ack"
    platform = staged_share / "em44"
    descriptor_dir = staged_share / "descr"
    for directory in (staging / "bin", staging / "lib", platform, descriptor_dir):
        directory.mkdir(parents=True, exist_ok=True)
    report = {"scope": "real EM 4/4 A68 frontend load-image preparation",
              "sources": {}, "tools": {}, "commands": [], "artifacts": {}, "passed": False}

    def source(path):
        path = ROOT / path
        report["sources"][str(path.relative_to(ROOT))] = sha(path)
        return path.read_bytes()

    def symlink(source_path, target_path):
        if not target_path.exists() and not target_path.is_symlink():
            target_path.symlink_to(source_path, target_is_directory=source_path.is_dir())

    symlink(args.ackdir / "lib/ack", staging / "lib/ack")
    for name in ("ack", "aal"):
        symlink(args.ackdir / "bin" / name, staging / "bin" / name)
        report["tools"][str(args.ackdir / "bin" / name)] = sha(args.ackdir / "bin" / name)
    for path in (args.ackdir / "share/ack").iterdir():
        if path.name not in ("descr", "em44"):
            symlink(path, staged_share / path.name)
    for path in (args.ackdir / "share/ack/descr").iterdir():
        if path.name != "em44":
            symlink(path, descriptor_dir / path.name)
    descriptor = source("plat/em22/descr").decode()
    for name in ("w", "wa", "p", "pa", "la", "fa", "da", "xa"):
        descriptor = re.sub(r"^var " + name + r"=2$", "var " + name + "=4", descriptor, flags=re.M)
    descriptor = descriptor.replace("var ARCH=em22", "var ARCH=em44").replace(
        "var PLATFORM=em22", "var PLATFORM=em44").replace(
        "var ALIGN=-a0:2 -a1:2 -a2:2 -a3:2", "var ALIGN=-a0:4 -a1:4 -a2:4 -a3:4").replace(
        "var MACHOPT_F=-m8", "var MACHOPT_F=-m10")
    (descriptor_dir / "em44").write_text(descriptor)
    report["descriptor"] = descriptor
    env = os.environ | {"ACKDIR": str(staging)}
    ack = [staging / "bin/ack", "-mem44", "-O1", "-P", "-I" + str(ROOT / "h"),
           "-I" + str(ROOT / "lang/pc/include"), "-I" + str(ROOT / "plat/em/include")]

    def run(label, command, stdout_file=None, check=True):
        command = [str(x) for x in command]
        row = {"step": label, "argv": command}
        report["commands"].append(row)
        result = subprocess.run(command, cwd=out, env=env, capture_output=True, timeout=60)
        row.update(exit=result.returncode, stderr=result.stderr.decode(errors="replace"))
        if stdout_file:
            stdout_file.write_bytes(result.stdout)
            row.update(stdoutFile=str(stdout_file.relative_to(out)), stdoutSha256=sha(stdout_file))
        else:
            row["stdout"] = result.stdout.decode(errors="replace")
        if check and result.returncode:
            raise RuntimeError(label + " failed")
        return result

    def listed_library_sources(path):
        tree = ast.parse(source(path).decode())
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id == "ackclibrary"]
        if len(calls) != 1:
            raise RuntimeError("expected one library source list in " + path)
        elements = next(keyword.value for keyword in calls[0].keywords if keyword.arg == "srcs").elts
        names = [ast.literal_eval(node) for node in elements]
        return [ROOT / Path(path).parent / name[2:] for name in names
                if name.startswith("./") and Path(name).suffix in (".c", ".e")]

    def library(name, paths):
        directory = out / name
        directory.mkdir(exist_ok=True)
        objects = []
        for index, path in enumerate(paths):
            if path.is_relative_to(ROOT) and not path.is_relative_to(out):
                source(path)
            obj = directory / ("m%04d.m" % index)
            run("compile " + name + " " + path.name,
                ack + ["-LIB", "-c.m", "-o", obj, path])
            objects.append(obj)
        archive = platform / (name + ".a")
        archive.unlink(missing_ok=True)
        run("archive " + name, [staging / "bin/aal", "cr", archive] + objects)
        report["artifacts"][name] = {"sha256": sha(archive), "bytes": archive.stat().st_size,
                                     "members": len(objects)}

    try:
        source("scripts/probe-a68-em44.py")
        for name in ("em_cemcom.ansi", "cpp.ansi", "em_opt", "em_encode", "em_ass"):
            path = args.ackdir / "lib/ack" / name
            report["tools"][str(path)] = sha(path)
        generated = out / "generated"
        generated.mkdir(exist_ok=True)
        source("util/cmisc/tabgen.c")
        run("build character table generator", [args.cc, "-DUNREACHABLE_CODE=__builtin_unreachable()",
             "-o", out / "tabgen", ROOT / "util/cmisc/tabgen.c"])
        source("lang/cem/libcc.ansi/core/ctype/char.tab")
        run("generate character table", [out / "tabgen", "-f" + str(ROOT / "lang/cem/libcc.ansi/core/ctype/char.tab")],
            stdout_file=generated / "ctype.c")
        source("lang/cem/libcc.ansi/core/ctype/genfiles")
        run("generate ctype functions", ["sh", ROOT / "lang/cem/libcc.ansi/core/ctype/genfiles", generated])
        library("libc", listed_library_sources("lang/cem/libcc.ansi/build.py") + sorted(generated.glob("*.c")))
        library("libpascal", listed_library_sources("lang/pc/libpc/build.py"))
        source("plat/em22/libsys/build.py")
        library("libsys", sorted(path for path in (ROOT / "plat/em/libsys").iterdir()
                                 if path.suffix in (".c", ".e")))
        library("libend", listed_library_sources("mach/em22/libend/build.py"))
        for name, path in (("c-ansi.m", "lang/cem/libcc.ansi/head_ac.e"),
                           ("pascal.m", "lang/pc/libpc/head_pc.e")):
            source(path)
            run("build startup " + name, ack + ["-c.m", "-o", platform / name, ROOT / path])
            report["artifacts"][name] = {"sha256": sha(platform / name), "bytes": (platform / name).stat().st_size}
        modules = ("a68-lx2", "a68-lx4", "a68-lx1s1", "a68s1ce", "a68s1cg", "a68s1md",
                   "a68s1s1", "a68s1s2", "a68s1pa")
        inputs = [ROOT / "lang/a68s/aem/pcalls.e", ROOT / "lang/a68s/aem/getaddr.e"]
        inputs += [args.frontend / (name + "-adapted.e") for name in modules]
        inputs += [ROOT / "tests/a68-bootstrap/ini-adapter.c", ROOT / "tests/a68-bootstrap/heap.c"]
        for path in inputs:
            if path.is_relative_to(ROOT) and not path.is_relative_to(args.frontend):
                source(path)
            else:
                report["tools"][str(path)] = sha(path)
        program = out / "a68s44.out"
        run("link actual Algol compiler EM44", ack + ["-.p", "-o", program] + inputs)
        report["artifacts"][program.name] = {"sha256": sha(program), "bytes": program.stat().st_size}
        report["passed"] = True
    except Exception as error:
        report["failure"] = str(error)
    (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "artifacts", "failure") if key in report}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
