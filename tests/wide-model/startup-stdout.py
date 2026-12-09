#!/usr/bin/env python3
"""Exercise bounded stdout through ACK's actual 4/8 EM write glue."""

import argparse
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LIBC = ROOT / "lang/cem/libcc.ansi"
LIBSYS = ROOT / "plat/em/libsys"
BUDGET = 256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=ROOT / ".obj/w2/staging")
    parser.add_argument("--em-int", type=Path, help="override the staged interpreter")
    parser.add_argument("--workdir", type=Path, default=ROOT / ".obj/startup-stdout")
    opts = parser.parse_args()
    stage = opts.staging.resolve()
    tools = stage / "lib/ack"
    ack = stage / "bin/ack"
    runner = opts.em_int.resolve() if opts.em_int else tools / "em_int"
    for path in (runner, ack, *(tools / n for n in ("cpp.ansi", "em_cemcom.ansi", "em_encode", "em_ass"))):
        if not path.is_file():
            print(f"SKIP missing {path}")
            return 77
    work = opts.workdir.resolve()
    work.mkdir(parents=True, exist_ok=True)

    def build(*cmd, **kwargs):
        subprocess.run(cmd, cwd=work, check=True, timeout=30, **kwargs)

    def cpp(name, path, prefix="EM_"):
        # The .e inputs need direct CPP invocation for the 4/8 widths.
        with (work / f"{name}.em").open("wb") as out:
            build(tools / "cpp.ansi", "-P", f"-D{prefix}WSIZE=4", f"-D{prefix}PSIZE=8",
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

    cpp("head", LIBC / "head_ac.e", "_EM_")
    cpp("libsys-exit", LIBSYS / "_exit.e")
    cpp("libsys-write", LIBSYS / "write.e")
    cpp("libsys-errno", LIBSYS / "errno.e")
    compile_c("environ", LIBC / "core/stdlib/environ.c")
    compile_c("libc-exit", LIBC / "sys/exit/exit.c")
    # The phase size override controls C layout but not the driver's CPP
    # definitions. Preprocess with the wide header model before running ACK C.
    with (work / "stdout.i").open("wb") as out:
        includes = stage / "share/ack"
        build(tools / "cpp.ansi", "-D__unix", "-D__ACK", "-D_EM_WSIZE=4",
              "-D_EM_PSIZE=8", "-D_EM_LSIZE=8", "-D_EM_SSIZE=2",
              f"-I{includes / 'em/include'}", f"-I{includes / 'include/ansi'}",
              HERE / "startup-stdout.c", stdout=out)
    build(tools / "em_cemcom.ansi", "-Vw4.4i4.4p8.8f4.4s2.2l8.8d8.4x8.4", "-L",
          "stdout.i", "stdout.k")
    build(ack, "-mem44", "-O", "-c.m", "stdout.k", "-o", "stdout.m",
          env={"ACKDIR": str(stage), "PATH": "/usr/bin:/bin"})
    encode("end-marker", " mes 2,4,8\n exa _end\n_end\n bss 4,0,1\n")
    write = ("libsys-write.k", "libsys-errno.k")
    real = link("startup-stdout", "head.k", "stdout.m", "environ.m", "libc-exit.m",
                "libsys-exit.k", *write, "end-marker.k")

    results = []

    def check(label, image, status, stdout=b"", *args, diagnostic=b"", mode=("--wide-shared",)):
        run = subprocess.run(["em_int", *mode, image, *args], executable=runner, cwd=work,
                             capture_output=True, timeout=10,
                             env={"ASAN_OPTIONS": "detect_leaks=0"})
        ok = (run.returncode == status and run.stdout == stdout
              and (diagnostic in run.stderr if diagnostic else not run.stderr)
              and not (work / "int.core").exists())
        results.append(ok)
        observed = f"{len(run.stdout)} exact bytes" if ok and len(run.stdout) > 32 else repr(run.stdout)
        print(f"{'PASS' if ok else 'FAIL'} {label}: exit {run.returncode}, "
              f"stdout {observed}, stderr {run.stderr.strip()!r}")

    check("real ACK startup/write/exit", real, 19, b"ACK 4/8\n", "ACK", " 4/8\n")
    check("stdout follows guest argv bytes", real, 19, b"out!\r\n!?", "out", "!\r\n!?")
    check("no write on missing arguments", real, 19)
    check("default mode refuses 4/8", real, 1, mode=(), diagnostic=b"Bad pointersize")
    check("frozen mode unchanged", real, 1, mode=("--wide",),
          diagnostic=b"requires one entry procedure")

    def call(fd, count, address="payload"):
        return f" lde count{count}\n lae {address}\n loc {fd}\n cal $write\n asp 20\n"

    def fixture(name, body, status, stdout=b"", diagnostic=b"", glue="libsys-write.k"):
        counts = (0, 4, 128, BUDGET, (1 << 32) + 4)
        encode(name, " mes 2,4,8\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n" + body
               + " loc 19\n ret 4\n end 0\n"
               + "".join(f"count{n}\n rom {n}I8\n" for n in counts)
               + "payload\n con 65U1,0U1,255U1,10U1\n hol 124,0,1\ntail\n rom 88I4\n")
        check(name, link(name, f"{name}.k", glue, "libsys-errno.k"), status, stdout,
              diagnostic=diagnostic)

    def check_count(count):
        return (f" lfr 8\n lde count{count}\n cmp\n loc 0\n bne *1\n"
                " bra *2\n1\n loc 20\n ret 4\n2\n")

    fixture("binary bytes and 8-byte result", call(1, 4) + check_count(4), 19, b"A\x00\xff\n")
    fixture("zero count and 8-byte result", call(1, 0) + check_count(0), 19)
    fixture("stderr is not a guest destination", call(2, 4), 1, diagnostic=b"stdout descriptor")
    fixture("full 8-byte count checked", call(1, (1 << 32) + 4), 1,
            diagnostic=b"stdout byte budget")
    half = b"A\x00\xff\n" + bytes(124)
    fixture("cumulative budget exact boundary", call(1, 128) * 2, 19, half * 2)
    fixture("cumulative budget refuses next write", call(1, 128) * 2 + call(1, 4), 1,
            half * 2, diagnostic=b"stdout byte budget")
    fixture("request exceeds available guest bytes", call(1, BUDGET, "tail"), 1,
            diagnostic=b"stdout source span")
    fixture("stdout call requires packed arguments", " cal $write\n", 1,
            diagnostic=b"insufficient operand bytes")

    source = (work / "libsys-write.em").read_text(encoding="ascii")
    for name, old, new in (("other-monitor", " loc 4\n mon", " loc 5\n mon"),
                           ("other-success-edge", " bra *2", " bra *1")):
        if old not in source:
            raise AssertionError(f"missing write glue control: {old!r}")
        encode(name + "-glue", source.replace(old, new, 1))
        fixture(name, call(1, 4), 1, diagnostic=b"unsupported opcode", glue=name + "-glue.k")

    print(f"{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())