#!/usr/bin/env python3
"""Execute DOS Occam and real DOS/BIOS channel protocols in bounded DOSBox.

Use a staging tree containing the DOS Occam archives (the platform-links gate
can construct a private staging copy). Protected mode needs real CWSDPMI.
DOSBox's host exit code is not the program result: a real INT 21h launcher
records the DOS termination word, and every cell checks output/diagnostics.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("hello", "tests/occam/hello.ocm", None, b"ACK\n"),
    ("byte-width", "tests/occam/byte-width.ocm", None, b"BYTE\n"),
    ("use_prnt", "lang/occam/test/use_prnt.ocm", None,
     b"philosopher 2048 eats ice\nphil.                65536 also\n10 times 10 makes 100\n"),
    ("copy", "lang/occam/test/copy.ocm", b"Occam channels\n\x00\xff",
     b"Occam channels\n\x00\xff"),
    ("integers", "tests/occam/integers.ocm", None,
     b"65536\n-70000\n2147483647\n-2147483648\n"),
    ("channels", "tests/occam/channels.ocm", None, b"100000\nABCD\n"),
    ("arrays", "tests/occam/arrays.ocm", None,
     b"separate strings\nadjacent strings\nabcd\nc\n"),
    ("files", "tests/occam/files.ocm", None, b"A\n"),
    ("matmul", "lang/occam/test/matmul.ocm", b"2 1 2 3 4 5 6 7 8\n",
     b"n?\nA?\nx?\nk?\ny[0]=   24\ny[1]=   47\n"),
    ("xxtoy", "lang/occam/test/xxtoy.ocm", b"a" * 32 + b"X\n", b"fX\n"),
    ("alt-input", "tests/occam/alt-input.ocm", None, b"ready\n"),
    ("terminal-redirected", "tests/occam/terminal.ocm", b"Q", b"Q\n"),
    ("bounds", "tests/occam/bounds.ocm", None, b""),
    ("deadlock", "tests/occam/deadlock.ocm", None, b""),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(directory):
    return {str(p.relative_to(directory)): sha(p)
            for p in sorted(directory.rglob("*")) if p.is_file()}


def run(argv, cwd, env, timeout):
    record = {"command": [str(a) for a in argv]}
    try:
        result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
        record.update(exitCode=result.returncode, timedOut=False,
                      stdoutHex=result.stdout.hex(), stderrHex=result.stderr.hex())
    except subprocess.TimeoutExpired as error:
        record.update(exitCode=None, timedOut=True,
                      stdoutHex=(error.stdout or b"").hex(), stderrHex=(error.stderr or b"").hex())
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--dosbox", default="dosbox-x")
    parser.add_argument("--flavor", choices=("dosbox", "dosbox-x"), default="dosbox-x")
    parser.add_argument("--cwsdpmi", type=Path, required=True)
    parser.add_argument("--target", choices=("msdos86", "msdos386"), action="append")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    runner = Path(shutil.which(args.dosbox) or args.dosbox).resolve()
    dpmi = args.cwsdpmi.resolve()
    if output.exists():
        parser.error("use a fresh output directory")
    if not runner.is_file() or not dpmi.is_file():
        parser.error("DOSBox-X and CWSDPMI must be real existing executables")
    output.mkdir(parents=True)
    config = output / "dosbox.conf"
    config.write_text("[sdl]\nfullscreen=false\noutput=surface\n[cpu]\ncore=normal\ncycles=max\n"
                      "[mixer]\nnosound=true\n[midi]\nmididevice=none\n[dos]\nxms=true\nems=true\numb=true\n")
    targets = args.target or ["msdos86", "msdos386"]
    inputs = [Path(__file__).resolve(), ROOT / "h/ocm_chan.h"]
    inputs += [ROOT / path for _, path, _, _ in CASES]
    inputs += [ROOT / "tests/occam" / name for name in
               ("dos-protocol.c", "dos-key86.s", "dos-key386.s", "dos-runner.s")]
    inputs += list((ROOT / "lang/occam/lib").glob("*.c"))
    inputs += list((ROOT / "lang/occam/lib/adapters").glob("dos*"))
    inputs += [ROOT / "plat/msdos/libsys" / name for name in ("open.c", "write.c", "libsys.h")]
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in sorted(set(inputs))}
    staged = inventory(staging)
    dep_hashes = {"dosbox": sha(runner), "cwsdpmi": sha(dpmi)}
    env = dict(os.environ, ACKDIR=str(staging), SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    report = {"schemaVersion": 1, "status": "running",
              "scope": "Native ACK compile/link and " + args.flavor + " DOS/BIOS execution; msdos386 uses real CWSDPMI; no physical DOS hardware claim",
              "sourceRevision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "sourceSha256": hashes, "inputStagingSha256": staged,
              "dependencies": dep_hashes, "configuration": config.read_text(),
              "runnerVersion": run([runner, "-version"], output, env, 10),
              "launchers": [], "cells": []}
    negative_line = next(i for i, line in enumerate((ROOT / "tests/occam/dos-protocol.c").read_text().splitlines(), 1)
                         if "check(sizeof(chan) == 1)" in line)
    failed = False
    try:
        for target in targets:
            target_directory = output / target
            target_directory.mkdir(parents=True)
            launcher = target_directory / "RUNNER.COM"
            argv = [staging / "bin/ack", "-mmsdos86", "-o", launcher]
            if target == "msdos386":
                argv.append("-DTARGET386=1")
            argv.append(ROOT / "tests/occam/dos-runner.s")
            built_launcher = run(argv, target_directory, env, 60)
            if built_launcher["exitCode"] or not launcher.is_file():
                raise RuntimeError("could not build real DOS test launcher")
            report["launchers"].append({"target": target, "compile": built_launcher,
                                        "artifactSha256": sha(launcher), "artifactBytes": launcher.stat().st_size})
            for opt in (0, 1):
                fixtures = [(name, path, data, expected, False) for name, path, data, expected in CASES]
                fixtures += [("dos-protocol", "tests/occam/dos-protocol.c", None,
                              b"dos-occam protocol passed\n", False),
                             ("dos-protocol-bad-oracle", "tests/occam/dos-protocol.c", None,
                              ("dos-occam protocol FAILED\ncheck at line %d\n" % negative_line).encode(), True)]
                for name, source, data, expected, negative in fixtures:
                    directory = output / target / (name + "-O" + str(opt))
                    directory.mkdir(parents=True)
                    image = directory / ("TEST.COM" if target == "msdos86" else "TEST.EXE")
                    argv = [staging / "bin/ack", "-m" + target, "-O" + str(opt), "-o", image]
                    if name.startswith("dos-protocol"):
                        argv += ["-I" + str(ROOT / p) for p in
                                 ("h", "lang/occam/lib", "lang/occam/lib/adapters", "plat/msdos/libsys")]
                        if negative:
                            argv.append("-DEXPECT_BAD_LAYOUT=1")
                        argv += [ROOT / source, ROOT / "tests/occam" / ("dos-key" + target[5:] + ".s"), "-loccam"]
                    else:
                        argv.append(ROOT / source)
                    compiled = run(argv, directory, env, 60)
                    row = {"target": target, "case": name, "optimization": opt,
                           "negativeControl": negative, "compile": compiled, "passed": False}
                    report["cells"].append(row)
                    if compiled["exitCode"] or compiled["timedOut"] or not image.is_file():
                        failed = True
                        print(target, name, opt, "COMPILE FAILED", flush=True)
                        continue
                    row.update(artifactSha256=sha(image), artifactBytes=image.stat().st_size)
                    lines = ["@echo off"]
                    if target == "msdos386":
                        shutil.copyfile(dpmi, directory / "CWSDPMI.EXE")
                        lines += ["CWSDPMI -p -s-"]
                    shutil.copyfile(launcher, directory / "RUNNER.COM")
                    if data is not None:
                        (directory / "STDIN.BIN").write_bytes(data)
                    lines += ["RUNNER.COM", "exit"]
                    (directory / "RUN.BAT").write_bytes(("\r\n".join(lines) + "\r\n").encode())
                    runner_flags = ["-fastlaunch"] if args.flavor == "dosbox-x" else []
                    executed = run([runner, *runner_flags, "-conf", config,
                                    "-c", "mount c " + str(directory), "-c", "c:", "-c", "RUN.BAT"], directory, env, 25)
                    row["runner"] = executed
                    files = {p.name.upper(): p for p in directory.iterdir() if p.is_file()}
                    actual = files["STDOUT.TXT"].read_bytes() if "STDOUT.TXT" in files else None
                    errors = files["STDERR.TXT"].read_bytes() if "STDERR.TXT" in files else None
                    result = files["RESULT.BIN"].read_bytes() if "RESULT.BIN" in files else None
                    diagnostic = {"bounds": b"array bound error", "deadlock": b"DEADLOCK"}.get(name)
                    expect_failure = negative or diagnostic is not None
                    expected = expected.replace(b"\n", b"\r\n")
                    row.update(stdoutHex=None if actual is None else actual.hex(),
                               stderrHex=None if errors is None else errors.hex(),
                               dosResultHex=None if result is None else result.hex(),
                               expectedStdoutHex=expected.hex(), expectedNonzero=expect_failure)
                    expected_exit = 134 if diagnostic is not None else (1 if negative else 0)
                    row["expectedDosExit"] = expected_exit
                    passed = (executed["exitCode"] == 0 and not executed["timedOut"]
                              and result == bytes((expected_exit, 0))
                              and actual == expected and errors is not None)
                    if diagnostic is None:
                        passed = passed and errors == b""
                    else:
                        row["expectedDiagnostic"] = diagnostic.decode()
                        passed = passed and diagnostic in errors
                    if name.startswith("dos-protocol") and not negative:
                        row["createdFiles"] = {n: files[n].read_bytes().hex()
                                               for n in ("BYTES.BIN", "TEXT.TXT") if n in files}
                        passed = (passed and row["createdFiles"] == {
                            "BYTES.BIN": b"\0\xffA\n\x1a\rZ".hex(), "TEXT.TXT": b"a\r\nb\r\nc".hex()})
                    row["passed"] = bool(passed)
                    failed = failed or not passed
                    print(target, name, "O" + str(opt), "passed" if passed else "FAILED", flush=True)
    except BaseException:
        failed = True
        raise
    finally:
        if hashes != {str(p.relative_to(ROOT)): sha(p) for p in sorted(set(inputs))}:
            failed = True
            report["error"] = "source inputs changed during qualification"
        if staged != inventory(staging) or dep_hashes != {"dosbox": sha(runner), "cwsdpmi": sha(dpmi)}:
            failed = True
            report["error"] = "compiler or execution dependencies changed during qualification"
        report["status"] = "failed" if failed else "passed"
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
