#!/usr/bin/env python3
"""Run ACK's plat test sets on an 8051 platform, on CrispStrobe/emu8051-stc.

The plat test suite (tests/plat/build.py) needs a runner inside the build;
emu8051-stc is an external, pinned dependency, so this script drives the
same tests from outside: each test is compiled with the staged ack for the
platform, run with emu8051-run, and must print @@FINISHED with no @@FAIL.
The UART output ends with the platform's status byte (see plat/stc12).

    i51-suite.py --staging <ack prefix> --emu8051-run <runner> [--plat stc12]
                 [--part 0] [--sets core,bugs,m2] [--skip name,...]
"""
import argparse
import ast
from contextlib import nullcontext
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def test_sets(root):
    """allsets from tests/plat/build.py, without importing the build."""
    text = (root / "tests/plat/build.py").read_text()
    m = re.search(r"^allsets = (\{.*?^\})", text, re.S | re.M)
    return ast.literal_eval(m.group(1))


def expected_pascal_heap_limit(language, stdout, stderr, declared):
    """Recognize the compact Pascal EHEAP path only in a declared exclusion.

    A smaller static image can reach NEW and fail its allocation instead of
    trapping at reset with 0xED. Neither an arbitrary status 0x12 nor output
    from another language establishes that resource limit.
    """
    return (declared and language == "p" and not stderr
            and stdout == b": error number 17\n\x12")


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--part", default="0", help="emu8051-stc part id")
    p.add_argument("--sets", default="core,bugs,m2,floats")
    p.add_argument("--skip", default="", help="comma-separated test names")
    p.add_argument("--cycles", default="200000000")
    p.add_argument("--output", type=Path,
                   help="retain per-test artifacts, compiler/UART logs and qualification.json")
    p.add_argument("--extra", default="mach/i51/tests",
                   help="directory of further C tests for the platform (set 'i51')")
    p.add_argument("--no-mem", default="",
                   help="tests expected not to fit the part: data/stack (0xED) or "
                        "code (larger than flash), or exact Pascal heap exhaustion; "
                        "any other such test is a failure")
    args = p.parse_args()
    staging = args.staging.resolve()
    ack = staging / "bin" / "ack"
    runner = args.emu8051_run.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    lib = root / "tests/plat/lib"
    skip = set(filter(None, args.skip.split(",")))
    nomem = set(filter(None, args.no_mem.split(",")))

    results = {}
    report = None
    if args.output:
        args.output = args.output.resolve()
        args.output.mkdir(parents=True, exist_ok=True)
        digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        report = {"schemaVersion": 1, "status": "running",
                  "sourceRevision": subprocess.check_output(
                      ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
                  "harnessSha256": digest(Path(__file__)),
                  "runnerSha256": digest(runner),
                  "stagingSha256": {str(f.relative_to(staging)): digest(f)
                      for f in sorted(staging.rglob("*")) if f.is_file()},
                  "target": args.plat, "part": args.part, "cycles": args.cycles,
                  "noMemoryExpected": sorted(nomem), "skippedTests": sorted(skip),
                  "cases": []}

    def save():
        if report is not None:
            (args.output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")

    save()
    context = nullcontext(args.output) if args.output else tempfile.TemporaryDirectory()
    with context as tmp:
        tmp = Path(tmp)
        subprocess.run([str(ack), f"-m{args.plat}", "-O", "-c", "-o", "test.o",
                        str(lib / "test.c")], cwd=tmp, env=env, check=True)
        sets = dict(test_sets(root))
        extra = root / args.extra
        if extra.is_dir():
            sets["i51"] = [str(f.relative_to(root)) + ",c,.c" for f in sorted(extra.glob("*.c"))]
        for set_name in args.sets.split(",") + (["i51"] if "i51" in sets else []):
            for entry in sets[set_name]:
                path, lang, *flags = entry.split(",")
                flags = flags[:-1]
                name = f"{set_name}/{Path(path).name}"
                row = {"name": name}
                if report is not None:
                    report["cases"].append(row)
                if Path(path).name in skip or name in skip:
                    results[name] = "skipped"
                    row["result"] = results[name]
                    save()
                    continue
                directory = tmp / set_name / Path(path).name if args.output else tmp
                directory.mkdir(parents=True, exist_ok=True)
                image = directory / (Path(path).name + ".ihx")
                image.unlink(missing_ok=True)
                src = root / entry if (root / entry).exists() else root / path
                # A fixture can request the optional floating stdio archive.
                m = re.search(r"i51-suite flags:([^\n*]*)", src.read_text(errors="replace"))
                if m:
                    flags = flags + m.group(1).split()
                compile_command = [str(ack), f"-m{args.plat}", "-O", *flags, f"-I{lib}",
                                     f"-.{lang}", "-o", str(image), str(src),
                                     str(tmp / "test.o")]
                cc = subprocess.run(compile_command, cwd=directory, env=env,
                                    capture_output=True, text=True, timeout=60)
                row.update(source=str(src.relative_to(root)),
                           sourceSha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                           testLibrarySha256=hashlib.sha256((lib / "test.c").read_bytes()).hexdigest(),
                           compile={"command": compile_command, "exitCode": cc.returncode,
                                    "stdout": cc.stdout, "stderr": cc.stderr})
                if cc.returncode != 0:
                    lines = (cc.stdout + cc.stderr).strip().splitlines()
                    msg = lines[-1] if lines else "compiler exited without a diagnostic"
                    if "the limit is" in msg:  # aslod -l: larger than the part's flash
                        results[name] = ("no-mem (expected)" if Path(path).name in nomem
                                         or name in nomem else "fail: too large: " + msg)
                    else:
                        results[name] = "build-failed: " + msg
                    row["result"] = results[name]
                    save()
                    continue
                run_command = [str(runner), "-p", args.part, "-n", args.cycles, str(image)]
                run = subprocess.run(run_command,
                                     stdin=subprocess.DEVNULL, capture_output=True, timeout=600)
                out = run.stdout
                row.update(artifactSha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                           imagePath=str(image.relative_to(tmp)),
                           imageBytes=max((int(line[3:7], 16) + int(line[1:3], 16)
                               for line in image.read_text().splitlines() if line[7:9] == "00"), default=0),
                           run={"command": run_command, "exitCode": run.returncode,
                                "stdoutHex": run.stdout.hex(), "stderrHex": run.stderr.hex()})
                text = out[:-1].decode("latin-1") if out else ""
                status = out[-1] if out else None
                if run.returncode != 0:
                    results[name] = "timeout"
                elif expected_pascal_heap_limit(lang, out, run.stderr,
                        Path(path).name in nomem or name in nomem):
                    results[name] = "no-mem (expected)"
                elif status == 0xED:  # at reset, or a stack/heap overflow later
                    results[name] = ("no-mem (expected)" if Path(path).name in nomem
                                     or name in nomem else "fail: no-mem")
                elif "@@FAIL" in text:
                    results[name] = "fail: " + " ".join(re.findall(r"@@FAIL[^\n]*", text))
                elif "@@FINISHED" in text and status == 0:
                    results[name] = "pass"
                else:
                    results[name] = f"fail: status {status:#04x}" if status is not None else "fail: no output"
                row["result"] = results[name]
                save()

    width = max(len(n) for n in results)
    for name, result in results.items():
        print(f"{name:{width}}  {result}")
    passed = sum(r == "pass" for r in results.values())
    expected = sum(r == "no-mem (expected)" for r in results.values())
    ran = sum(r != "skipped" for r in results.values()) - expected
    print(f"{passed}/{ran} passed"
          + (f", {expected} too large for the part (expected)" if expected else "")
          + (f", {len(results) - ran - expected} skipped" if len(results) - ran - expected else ""))
    if report is not None:
        report.update(status="passed" if passed == ran else "failed",
                      summary={"passed": passed, "executed": ran, "noMemoryExpected": expected,
                               "skipped": len(results) - ran - expected})
        save()
    return 0 if passed == ran else 1


if __name__ == "__main__":
    sys.exit(main())
