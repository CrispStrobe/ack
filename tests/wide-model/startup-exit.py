#!/usr/bin/env python3
"""Run unmodified ACK C startup with a bounded status-only $exit shim."""

import argparse
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LIBC = ROOT / "lang/cem/libcc.ansi"
ENTRY = " mes 2,4,8\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n"
LEAF = " exp $exit\n pro $exit,0\n lol 0\n loc 1\n mon\n end 0\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=ROOT / ".obj/w2/staging")
    parser.add_argument("--em-int", type=Path, help="override the staged interpreter")
    parser.add_argument("--workdir", type=Path, default=ROOT / ".obj/startup-exit")
    opts = parser.parse_args()
    stage = opts.staging.resolve()
    tools = stage / "lib/ack"
    ack = stage / "bin/ack"
    runner = opts.em_int.resolve() if opts.em_int else tools / "em_int"
    for path in (runner, ack, *(tools / n for n in ("cpp.ansi", "em_encode", "em_ass"))):
        if not path.is_file():
            print(f"SKIP missing {path}")
            return 77
    work = opts.workdir.resolve()
    work.mkdir(parents=True, exist_ok=True)

    def build(*cmd, **kwargs):
        subprocess.run(cmd, cwd=work, check=True, timeout=30, **kwargs)

    def cpp(name, path, word, pointer):
        # The normal em44 driver supplies 4/4 CPP macros for .e inputs;
        # invoke the same preprocessor directly with the 4/8 sizes instead.
        with (work / f"{name}.em").open("wb") as out:
            build(tools / "cpp.ansi", "-P", f"-D{word}=4", f"-D{pointer}=8",
                  f"-I{ROOT / 'h'}", path, stdout=out)
        build(tools / "em_encode", f"{name}.em", f"{name}.k")

    def compile_c(name, path):
        build(ack, "-mem44", "-Vl8.8p8.8", "-O", "-c.m", path, "-o", f"{name}.m",
              env={"ACKDIR": str(stage), "PATH": "/usr/bin:/bin"})

    def encode(name, source):
        (work / f"{name}.em").write_text(source, encoding="ascii")
        build(tools / "em_encode", f"{name}.em", f"{name}.k")

    def link(name, *modules):
        build(tools / "em_ass", "--wide", "-o", f"{name}.out", *modules)
        return f"{name}.out"

    cpp("head", LIBC / "head_ac.e", "_EM_WSIZE", "_EM_PSIZE")
    compile_c("argv", HERE / "startup-c-argv.c")
    compile_c("environ", LIBC / "core/stdlib/environ.c")
    # Resolve head_ac.e's unused _end declaration (the em44 library's
    # em_end.e hardcodes mes 2,4,4). This is not an executable shim.
    encode("end-marker", " mes 2,4,8\n exa _end\n_end\n bss 4,0,1\n")
    # $exit is deliberately a test substitute for libc exit, shaped like
    # ACK's EM $_exit leaf. It cannot run atexit handlers or flush streams.
    encode("guest-exit-shim", " mes 2,4,8\n" + LEAF)
    startup = ("head.k", "argv.m", "environ.m")
    image = link("startup-exit", *startup, "guest-exit-shim.k", "end-marker.k")

    results = []

    def check(label, image, status, *args, diagnostic="", mode=("--wide-shared",)):
        run = subprocess.run(["em_int", *mode, image, *args], executable=runner, cwd=work,
                             capture_output=True, text=True, timeout=10,
                             env={"ACK_STARTUP_TEST": "host-only"})
        ok = (run.returncode == status and not run.stdout
              and (diagnostic in run.stderr if diagnostic else not run.stderr)
              and not (work / "int.core").exists())
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {label}: exit {run.returncode}, "
              f"stdout {run.stdout!r}, stderr {run.stderr.strip()!r}")

    check("ACK head_ac.e + C argv + guest exit shim", image, 99, "alpha")
    check("changed argc", image, 100, "alpha", "extra")
    check("changed argv byte", image, 124, "zebra")
    check("empty argument", image, 2, "")
    check("default mode still refuses 4/8", image, 1, "alpha",
          diagnostic="Bad pointersize in loadfile", mode=())
    check("frozen wide mode still refuses multiple procedures", image, 1,
          diagnostic="requires one entry procedure", mode=("--wide",))

    def fixture(name, body, status, diagnostic="", leaf=LEAF):
        encode(name, ENTRY + body + " end 0\n" + leaf)
        check(name, link(name, f"{name}.k"), status, diagnostic=diagnostic)

    fixture("status-low-byte", " loc 305419849\n cal $exit\n", 73)
    fixture("status-negative", " loc -1\n cal $exit\n", 255)
    fixture("status-zero-from-branch", " bra *1\n loc 99\n1\n loc 0\n cal $exit\n", 0)
    # The exit leaf is not necessarily the last text fragment; the entry
    # can itself be at the end of text with assembler padding after its CAL.
    encode("entry-last", " mes 2,4,8\n" + LEAF + ENTRY.split("\n", 1)[1]
           + " loc 42\n cal $exit\n end 0\n")
    check("entry-in-final-fragment", link("entry-last", "entry-last.k"), 42)
    fixture("unsupported-monitor-selector", " loc 42\n cal $exit\n", 1,
            "unsupported opcode", LEAF.replace(" loc 1\n", " loc 20\n"))
    fixture("no-continuation-after-monitor", " loc 42\n cal $exit\n", 1,
            "unsupported opcode", LEAF.replace(" end 0\n", " loc 42\n ret 4\n end 0\n"))
    fixture("no-continuation-after-exit-call", " loc 42\n cal $exit\n loc 0\n ret 4\n", 1,
            "guest exit must be called at the end of entry")
    fixture("nonreturning-entry-cannot-be-called", " loc 42\n cal $exit\n", 1,
            "nonreturning entry cannot be called",
            LEAF + " pro $helper,0\n cal $_m_a_i_n\n loc 42\n ret 4\n end 0\n")
    fixture("nested-caller-may-not-exit", " loc 42\n cal $exit\n", 1,
            "guest exit must be called at the end of entry",
            LEAF + " pro $helper,0\n loc 42\n cal $exit\n loc 0\n ret 4\n end 0\n")
    fixture("only-one-guest-exit-leaf", " loc 42\n cal $exit\n", 1,
            "more than one guest exit procedure", LEAF + LEAF.replace("$exit", "$second"))
    fixture("returning-target-is-not-terminal", " loc 42\n cal $exit\n", 1,
            "procedure must end at a return boundary", LEAF.replace(" loc 1\n mon\n", " ret 4\n"))
    fixture("no-return-in-nonreturning-entry", " loc 42\n ret 4\n loc 42\n cal $exit\n", 1,
            "return in nonreturning entry")
    fixture("exit-takes-exactly-one-status-word", " loc 0\n loc 42\n cal $exit\n", 1,
            "guest exit requires exactly one status word")
    fixture("exit-requires-a-status-word", " cal $exit\n", 1,
            "guest exit requires exactly one status word")

    compile_c("libc-exit", LIBC / "sys/exit/exit.c")
    cpp("libsys-exit", ROOT / "plat/em/libsys/_exit.e", "EM_WSIZE", "EM_PSIZE")
    real = link("startup-libc-exit", *startup, "libc-exit.m", "libsys-exit.k", "end-marker.k")
    check("actual libc exit remains unsupported", real, 1, "alpha", diagnostic="unsupported opcode")

    print(f"{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
