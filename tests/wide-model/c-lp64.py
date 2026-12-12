#!/usr/bin/env python3
"""Qualify ACK's LP64 headers using the actual CPP, cemcom and emitted EM."""

import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURE = HERE / "c-lp64.c"
DESCR = HERE / "c-lp64.descr"
HEADERS = ROOT / "lang/cem/libcc.ansi/headers"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--headers", type=Path, default=HEADERS,
                        help="actual ACK ANSI headers (override to replay RED)")
    parser.add_argument("--workdir", type=Path, default=ROOT / ".obj/c-lp64")
    opts = parser.parse_args()
    stage = opts.staging.resolve()
    tools = stage / "lib/ack"
    ack = stage / "bin/ack"
    includes = stage / "share/ack"
    headers = opts.headers.resolve()
    if not all((headers / name).is_file() for name in ("stddef.h", "stdint.h", "limits.h")):
        parser.error(f"missing ACK ANSI headers in {headers}")
    opts.workdir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="probe-", dir=opts.workdir.resolve()))
    print(f"Artifacts and exact command log: {work}", flush=True)
    env = dict(os.environ, ACKDIR=str(stage), TMPDIR=str(work))
    env.pop("ACKFE", None)

    def run(label, *cmd, driver=False):
        with (work / "commands.log").open("a") as log:
            prefix = f"ACKDIR={shlex.quote(str(stage))} " if driver else ""
            log.write(prefix + shlex.join(map(str, cmd)) + "\n")
        proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=30)
        (work / f"{label}.stdout").write_bytes(proc.stdout)
        (work / f"{label}.stderr").write_bytes(proc.stderr)
        return proc

    def require(ok, reason):
        if not ok:
            raise AssertionError(reason)

    def build(label, *cmd, driver=False):
        result = run(label, *cmd, driver=driver)
        require(result.returncode == 0,
                f"{label}: exit {result.returncode}\n{result.stderr.decode(errors='replace')}")
        return result.stdout

    def execute(label, status, *cmd):
        result = run(label, *cmd)
        require((result.returncode, result.stdout, result.stderr) == (status, b"", b""),
                f"{label}: expected silent exit {status}, got "
                f"{(result.returncode, result.stdout, result.stderr)!r}")
        print(f"PASS {label}: exit {status}")

    def image(label, compact, p, status):
        build(f"{label}-decode", tools / "em_decode", compact, f"{label}.em")
        emitted = (work / f"{label}.em").read_text().splitlines()
        require(f"mes 2,4,{p}" in {line.strip() for line in emitted},
                f"{label}: wrong EM size message")
        if p == 8:
            # cemcom emits unreachable fallthrough cleanup (asp -4) after
            # return. The bounded VM rejects it; remove it via stock em_opt.
            optimized = build(f"{label}-opt", tools / "em_opt", "-m10", compact)
            compact = f"{label}.m"
            (work / compact).write_bytes(optimized)
        # Test entry only; use 4/4's monitor exit or the wide bounded return.
        end = " loc 1\n mon\n" if p == 4 else " ret 4\n"
        (work / f"{label}-entry.em").write_text(
            f" mes 2,4,{p}\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n cal $main\n lfr 4\n"
            + end + " end 0\n", encoding="ascii")
        build(f"{label}-encode", tools / "em_encode", f"{label}-entry.em", f"{label}-entry.k")
        asm_mode = ("--wide",) if p == 8 else ()
        vm_mode = ("--wide-shared",) if p == 8 else ()
        build(f"{label}-link", tools / "em_ass", *asm_mode, "-o", f"{label}.out",
              f"{label}-entry.k", compact)
        execute(label, status, tools / "em_int", *vm_mode, f"{label}.out")

    inc = f"-I{headers}"
    lp64 = "-DEXPECT_LP64=1"
    build("host-compile", "cc", "-std=c99", "-pedantic-errors", "-Wall", "-Wextra", "-Werror",
          lp64, FIXTURE, "-o", "host")
    execute("host LP64 oracle", 44, "./host")

    build("driver-em44", ack, "-v", "-v", "-mem44", "-DEXPECT_LP64=0", inc,
          "-c.k", FIXTURE, "-o", "narrow.k", driver=True)
    image("stock EM44 4-4", "narrow.k", 4, 24)

    bad = run("driver-V-only", ack, "-v", "-v", "-mem44", "-Vl8.8p8.8", lp64, inc,
              "-c.k", FIXTURE, "-o", "override.k", driver=True)
    trace = bad.stderr + bad.stdout
    lines = FIXTURE.read_text().splitlines()
    failed = {lines[int(n) - 1].split(",", 1)[0].removeprefix("CHECK(")
              for n in re.findall(rb"line (\d+): array size is negative", bad.stderr)}
    require(bad.returncode == 1 and b"-D_EM_PSIZE=4" in trace and b"-D_EM_LSIZE=4" in trace
            and {"size_t_width", "ptrdiff_t_width", "intptr_t_width"} <= failed
            and failed.isdisjoint({"int_width", "long_width", "pointer_width", "int_max"}),
            f"-V-only control did not isolate CPP's narrow widths: {trace!r}")
    print(f"PASS -V-only control: CPP stayed narrow; rejected {', '.join(sorted(failed))}")

    # Exercise both positive paths, even on a baseline whose headers fail.
    errors = []
    for label in ("manual LP64", "descriptor LP64"):
        try:
            if label == "manual LP64":
                data = build("manual-cpp", tools / "cpp.ansi", "-D__unix", "-D__ACK",
                             "-D_EM_WSIZE=4", "-D_EM_PSIZE=8", "-D_EM_LSIZE=8", "-D_EM_SSIZE=2",
                             lp64, inc, f"-I{includes / 'em/include'}", f"-I{includes / 'include/ansi'}",
                             FIXTURE)
                (work / "manual.i").write_bytes(data)
                build("manual-cemcom", tools / "em_cemcom.ansi", "-Vw4.4i4.4p8.8f4.4s2.2l8.8d8.4x8.4",
                      "-L", "manual.i", "manual.k")
                image(label, "manual.k", 8, 44)
            else:
                build("driver-descr", ack, "-v", "-v", f"-m{DESCR}", lp64, inc,
                      "-c.k", FIXTURE, "-o", "descr.k", driver=True)
                image(label, "descr.k", 8, 44)
        except AssertionError as error:
            errors.append(error)
    for error in errors:
        print(f"FAIL {error}")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
