#!/usr/bin/env python3
"""Build and execute the historical Algol 68 runtime with a restored frontend.

This bounded native probe consumes the reproducible output of
probe-a68-bootstrap.py --full-frontend. It installs no platform or language
route. The source, commands, tools, diagnostics and output are recorded even
when a real compiler or runtime failure prevents execution.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = "101 2 103 104 105 111 21 122 123 124 125 32 41 150 151 152 153 154 155 161 112 13 119"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ackdir", type=Path, required=True)
    parser.add_argument("--frontend", type=Path, required=True)
    parser.add_argument("--backend", type=Path)
    parser.add_argument("--platform", default="linux386",
                        choices=("linux386", "linux68k", "linuxppc", "linuxmips",
                                 "osx386", "osxppc", "msdos386", "qemuppc", "rpi", "em44",
                                 "minix68k", "em24"))
    parser.add_argument("--runner", type=Path)
    parser.add_argument("--link-only", action="store_true",
                        help="record final artifacts without claiming execution")
    parser.add_argument("--frontend-host", choices=("linux386", "em44", "em24"), default="linux386")
    parser.add_argument("--frontend-runner", type=Path,
                        help="runner for the Linux i386 bootstrap tools; defaults to --runner")
    parser.add_argument("--workdir", type=Path, required=True)
    args = parser.parse_args()
    for key in ("ackdir", "frontend", "backend", "runner", "frontend_runner", "workdir"):
        value = getattr(args, key)
        if value:
            setattr(args, key, value.resolve())
    frontend_runner = args.frontend_runner or args.runner
    if not frontend_runner or (not args.link_only and not args.runner):
        parser.error("a frontend runner and, unless --link-only, a target runner are required")
    out = args.workdir
    out.mkdir(parents=True, exist_ok=True)
    src = ROOT / "lang/a68s/liba68s"
    env = os.environ | {"ACKDIR": str(args.ackdir)}
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    ack = [args.ackdir / "bin/ack", "-m" + args.platform, "-O1",
           "-I" + str(ROOT / "lang/pc/include"),
           "-I" + str(ROOT / "h"), "-I" + str(src)]
    if args.backend:
        ack.append("-Rbe=" + str(args.backend))
    model24 = args.platform in ("minix68k", "em24")
    base = BASE.rsplit("112 13 119", 1)[0] + "12 113 19" if model24 else BASE
    sizes = [4, 8, 18, 1024, 32, 2, 2, 2, 4] if model24 else [4, 8, 28, 1024, 32, 4, 4, 4, 4]
    frontend_name = "a68s24" if model24 else "a68s44"
    object_suffix = ".m" if args.platform in ("em24", "em44") else ".o"
    compile_flags = ["-LIB"] if args.platform in ("em24", "em44") else []
    report = {"platform": args.platform, "scope": "native historical Algol 68 runtime probe",
              "executionRequested": not args.link_only, "sources": {},
              "tools": {}, "commands": [], "artifacts": {}, "passed": False}

    def source(path):
        path = ROOT / path
        report["sources"][str(path.relative_to(ROOT))] = sha(path)
        return path.read_bytes()

    def run(label, command, stdin=None, stdout_file=None, check=True):
        command = [str(x) for x in command]
        row = {"step": label, "argv": command}
        report["commands"].append(row)
        try:
            result = subprocess.run(command, cwd=out, env=env, input=stdin,
                                    capture_output=True, timeout=30)
        except subprocess.TimeoutExpired as e:
            row.update(timeoutSeconds=30, stdoutHex=(e.stdout or b"").hex(),
                       stderrHex=(e.stderr or b"").hex())
            raise RuntimeError(label + " timed out") from e
        row.update(exit=result.returncode, stderr=result.stderr.decode(errors="replace"))
        if stdout_file:
            stdout_file.write_bytes(result.stdout)
            row.update(stdoutFile=stdout_file.name, stdoutBytes=len(result.stdout),
                       stdoutSha256=sha(stdout_file))
        else:
            row["stdout"] = result.stdout.decode(errors="replace")
        if check and result.returncode:
            raise RuntimeError(label + " failed")
        return result

    def tailor(name, flags=""):
        data = source("lang/a68s/liba68s/" + name)
        error = out / (name + ".tailor.err")
        result = run("tailor " + name, [frontend_runner, args.frontend / "tailor",
                     src / name, error], (base + " " + flags + " 300\n").encode())
        if error.read_bytes():
            raise RuntimeError("tailor diagnostics for " + name + ": " + error.read_text())
        return result.stdout

    def optimize_decode(name, compact):
        optimized = out / (name + ".m")
        run("optimize " + name, [args.ackdir / "lib/ack/em_opt", "-ml10" if model24 else "-m10", compact],
            stdout_file=optimized)
        decoded = out / (name + "-original.e")
        run("decode " + name, [args.ackdir / "lib/ack/em_decode", optimized],
            stdout_file=decoded)
        return decoded.read_bytes().replace(b"$m_a_i_n", b"$_m_a_i_n").replace(
            b"$_ini", b"$_c68ini")

    try:
        source("scripts/probe-a68-runtime.py")
        source("tests/a68-bootstrap/ini-adapter.c")
        source("lang/a68s/liba68s/ini.c")
        for path in ([args.backend] if args.backend else []) + ([args.runner] if args.runner else []) + [frontend_runner, args.ackdir / "bin/ack",
                     args.ackdir / "bin/aal", args.ackdir / "lib/ack/em_opt",
                     args.ackdir / "lib/ack/em_decode", args.ackdir / "lib/ack/cpp.ansi",
                     args.frontend / ("cpem-" + args.frontend_host), args.frontend / "tailor",
                     args.frontend / frontend_name, args.frontend / "init5.image"]:
            report["tools"][str(path)] = sha(path)
        for path in (args.ackdir / "share/ack" / args.platform).glob("*.a"):
            report["tools"][str(path)] = sha(path)
        for path in (src / "e.h", ROOT / "lang/pc/include/pc.h",
                     ROOT / "lang/pc/include/pc_file.h"):
            source(path)
        makefile = source("lang/a68s/liba68s/Makefile").decode().replace("\\\n", " ")

        def group(name):
            return re.search(r"^" + name + r"=(.*)$", makefile, re.M).group(1).split()

        (out / "rundecs.h").write_bytes(tailor("rundecs.p"))
        (out / "rundecsg.h").write_bytes(tailor("rundecs.p", "71"))
        objects = []
        for name in sum((group(g) for g in ("GFILES", "PFILES", "OPFILES", "SPFILES", "TFILES")), []) + ["run68g.p"]:
            stem = Path(name).stem
            data = (b'#include "rundecsg.h"\n' + source("lang/a68s/liba68s/" + name)
                    if name == "run68g.p" else tailor(name))
            pascal = out / name
            pascal.write_bytes(data)
            preprocessed = out / (stem + ".i")
            run("preprocess " + name, [args.ackdir / "lib/ack/cpp.ansi", "-P",
                "-DACK_A68_BIG_ENDIAN=" + str(int(args.platform in ("linux68k", "linuxppc", "osxppc", "qemuppc", "minix68k"))),
                "-I" + str(out), pascal], stdout_file=preprocessed)
            errors = out / (stem + ".err")
            control = "".join(str(size) + "\n" for size in sizes) + name + "\ne1.\n"
            errors.write_text(control)
            compact = out / (stem + ".k")
            run("emit " + name, [frontend_runner, args.frontend / ("cpem-" + args.frontend_host), compact, errors],
                preprocessed.read_bytes())
            report["commands"][-1].update(control=control, diagnostics=errors.read_text())
            if errors.read_bytes():
                raise RuntimeError("CPEM diagnostics for " + name)
            em = optimize_decode(stem, compact)
            if name == "run68g.p":
                em, count = re.subn(br' exp \$_m_a_i_n\n pro \$_m_a_i_n,.*? end [^\n]*\n',
                                    b'', em, flags=re.S)
                if count != 1:
                    raise RuntimeError("expected exactly one dummy runtime main")
            assembled = out / (stem + ".e")
            assembled.write_bytes(em)
            obj = out / (stem + object_suffix)
            run("assemble " + stem, ack + compile_flags + ["-.p", "-c" + object_suffix, "-o", obj, assembled])
            objects.append(obj)
        for name in group("CFILES") + group("EFILES"):
            data = source("lang/a68s/liba68s/" + name)
            input_path = src / name
            if name == "globale.e":
                input_path = out / "globale-adapted.e"
                input_path.write_bytes(data.replace(b"$_ini", b"$_c68ini"))
            obj = out / (Path(name).stem + object_suffix)
            run("compile " + name, ack + compile_flags + ["-P", "-c" + object_suffix, "-o", obj, input_path])
            objects.append(obj)
        library = out / "liba68s.a"
        library.unlink(missing_ok=True)
        run("archive runtime", [args.ackdir / "bin/aal", "cr", library] + objects)
        report["runtimeObjects"] = len(objects)
        report["artifacts"][library.name] = {"sha256": sha(library), "bytes": library.stat().st_size}
        fixtures = [("hello", b'.PR POINT .PR\n.BEGIN PRINT(("ACK Algol 68", NEWLINE)) .END\n',
                     b"ACK Algol 68\n", b"")]
        runtime = source("tests/a68-bootstrap/runtime.8")
        fixtures += [("runtime", runtime, b"Algol 68 runtime: 18 checks, 0 failures\n", b""),
                     ("runtime-negative", runtime.replace(b"SUM = 91", b"SUM = 92"),
                      b"Failed check 1\nAlgol 68 runtime: 18 checks, 1 failures\n", b"")]
        nested = source("tests/a68-bootstrap/nested.8")
        fixtures.append(("nested", nested, b"nested:55:49\n", b""))
        external = source("tests/a68-bootstrap/external-names.8")
        fixtures += [("external-names", external, b"external names passed\n", b""),
                     ("external-names-negative", external.replace(b"SQRT(16.0) - 4.0", b"SQRT(16.0) - 5.0"),
                      b"external names rejected expectation\n", b"")]
        transput = source("tests/a68-bootstrap/transput.8")
        fixtures += [("transput", transput, b"read:42:3.25\nwrite:-17\nput:25\n", b"42 3.25 -17\n"),
                     ("transput-altered-input", transput,
                      b"read:43:3.25\nwrite:-17\nput:26\n", b"43 3.25 -17\n")]
        report["cases"] = []
        for name, data, expected_body, stdin in fixtures:
            algol = out / (name + ".8")
            algol.write_bytes(data)
            compact = out / (name + ".k")
            listing = out / (name + ".lst")
            run("emit actual Algol " + name, [frontend_runner, args.frontend / frontend_name, algol,
                 compact, listing, args.frontend / "init5.image", "/dev/null"])
            report["commands"][-1].update(sourceSha256=sha(algol), listing=listing.read_text())
            em = out / (name + ".e")
            em.write_bytes(optimize_decode(name, compact))
            for optimization in (0, 1):
                program = out / (name + "-O" + str(optimization))
                prefix = [x for x in ack if x != "-O1"] + ["-O" + str(optimization)]
                run("link actual Algol " + program.name, prefix + ["-.p", "-o", program, em, library,
                     ROOT / "tests/a68-bootstrap/ini-adapter.c"])
                report["artifacts"][program.name] = {"sha256": sha(program), "bytes": program.stat().st_size}
                if args.link_only:
                    report["cases"].append({"fixture": name, "optimization": optimization,
                        "sourceSha256": sha(algol), "artifactSha256": sha(program),
                        "linked": True, "executed": False, "passed": True})
                    continue
                executed = run("execute actual Algol " + program.name, [args.runner, program], stdin=stdin, check=False)
                expected = (b"STARTING ...\n" + expected_body +
                            b"\n ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION\n")
                report["cases"].append({"fixture": name, "optimization": optimization,
                    "sourceSha256": sha(algol), "artifactSha256": sha(program),
                    "stdinHex": stdin.hex(), "exit": executed.returncode, "stdoutHex": executed.stdout.hex(),
                    "stderrHex": executed.stderr.hex(), "expectedStdoutHex": expected.hex(),
                    "passed": executed.returncode == 0 and executed.stdout == expected and not executed.stderr})
        report["passed"] = all(case["passed"] for case in report["cases"])
    except Exception as error:
        report["failure"] = str(error)
    (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "runtimeObjects", "cases", "failure")
                      if key in report}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
