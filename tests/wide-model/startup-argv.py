#!/usr/bin/env python3
"""Run bounded shared EM44W startup through an assembler-built argv witness."""

import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def program(body, locals_=0, extra=""):
    return (f" mes 2,4,8\n exp $_m_a_i_n\n pro $_m_a_i_n,{locals_}\n"
            f"{body} end {locals_}\n{extra}")


def witness(args):
    # The entry forwards exactly the packed 4/8 startup frame. The probe
    # consumes each pointer's two words, using only the Phase B LOI 4.
    entry = (" ldl 12\n ldl 4\n lol 0\n cal $probe\n asp 20\n"
             " lfr 4\n ret 4\n")
    probe = [" pro $probe,8\n"]

    def expect(code, value):
        probe.append(f"{code} loc {value}\n bne *1\n")

    def vector_word(parameter, off):
        return f" ldl {parameter}\n adp {off}\n loi 4\n"

    expect(" lol 0\n", len(args))
    probe.append(" lal -8\n sdl -8\n")
    expect(" lol -4\n", 1)  # mapped stack address above 4 GiB
    for index, arg in enumerate(args):
        # Reconstruct the pointer from the independently loaded high and low
        # words; dereference it to check the string, NUL and word padding.
        off = 8 * index
        raw = arg.encode("ascii") + b"\0"
        raw += b"\0" * (-len(raw) % 4)
        for pos in range(0, len(raw), 4):
            expect(vector_word(4, off + 4) + vector_word(4, off)
                   + f" adp {pos}\n loi 4\n", int.from_bytes(raw[pos:pos+4], "little"))
    for parameter, off in ((4, 8 * len(args)), (12, 0)):
        expect(vector_word(parameter, off), 0)
        expect(vector_word(parameter, off + 4), 0)
    probe.append(" loc 42\n ret 4\n1\n loc 90\n ret 4\n end 8\n")
    return program(entry, extra="".join(probe))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=ROOT / ".obj/w2/staging")
    parser.add_argument("--em-int", type=Path, help="override the staged interpreter")
    parser.add_argument("--workdir", type=Path, default=ROOT / ".obj/startup-argv")
    opts = parser.parse_args()
    tools = opts.staging.resolve() / "lib/ack"
    runner = opts.em_int.resolve() if opts.em_int else tools / "em_int"
    for required in (runner, tools / "em_encode", tools / "em_ass"):
        if not required.is_file():
            print(f"SKIP missing {required}")
            return 77
    opts.workdir.mkdir(parents=True, exist_ok=True)

    def assemble(name, source):
        (opts.workdir / f"{name}.em").write_text(source, encoding="ascii")
        for command in ([tools / "em_encode", f"{name}.em", f"{name}.k"],
                        [tools / "em_ass", "--wide", "-o", f"{name}.out", f"{name}.k"]):
            subprocess.run(command, cwd=opts.workdir, check=True, timeout=10)
        return f"{name}.out"

    good = []

    def check(label, command, expected, diagnostic=""):
        run = subprocess.run(["em_int", *command], executable=runner, cwd=opts.workdir,
                             env={"ACK_STARTUP_SENTINEL": "do not inherit"},
                             capture_output=True, text=True, timeout=10)
        ok = (run.returncode == expected and not run.stdout
              and (diagnostic in run.stderr if diagnostic else not run.stderr)
              and not (opts.workdir / "int.core").exists())
        good.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {label}: exit {run.returncode}, "
              f"stdout {run.stdout!r}, stderr {run.stderr.strip()!r}")

    shared = "--wide-shared"
    args = ("-1st", "b2--tail")
    image = assemble("args", witness(("args.out", *args)))
    check("argc=3, packed argv/envp and strings", (shared, image, *args), 42)
    check("changed second argument", (shared, image, args[0], "b2--fail"), 90)
    check("default refuses wide startup image", (image,), 1, "Bad pointersize in loadfile")
    check("frozen runner still refuses guest args", ("--wide", image, *args), 1,
          "usage: em_int --wide image.out")
    image = assemble("one", witness(("one.out",)))
    check("image-only argc=1", (shared, image), 42)
    image = assemble("empty", witness(("empty.out", "")))
    check("empty argument is not the vector terminator", (shared, image, ""), 42)
    image = assemble("lim", program(" loc 42\n ret 4\n"))
    # 32 vector bytes + 8 for lim.out + (4055 + 1) for the last arg = 4096.
    check("exact argv data budget", (shared, image, "a" * 4055), 42)
    check("strings exceed argv data budget", (shared, image, "a" * 4056), 1,
          "startup argument data budget exhausted")
    check("vector exceeds argv data budget", (shared, image, *("",) * 513), 1,
          "startup argument data budget exhausted")
    image = assemble("stack-fit", program(" loc 42\n ret 4\n", locals_=936))
    check("exact startup stack backing incl. result", (shared, image), 42)
    image = assemble("stack-full", program(" loc 42\n ret 4\n", locals_=940))
    check("entry frame fills startup stack backing", (shared, image), 1, "stack budget exhausted")
    image = assemble("stack-over", program(" loc 42\n ret 4\n", locals_=944))
    check("entry frame cannot fit startup stack backing", (shared, image), 1,
          "stack budget exhausted by startup frame")
    # The scanner must refuse MON even though guest execution cannot reach it.
    image = assemble("mon", program(" bra *1\n mon\n1\n loc 42\n ret 4\n"))
    check("monitor opcode still refused", (shared, image, "unused"), 1, "unsupported opcode")
    # This program has only the 12-byte implicit GDA; startup storage is not
    # part of the original external-load admission range.
    image = assemble("external", program(" bra *1\n lde 12\n1\n loc 42\n ret 4\n"))
    check("external load admission excludes startup storage", (shared, image), 1,
          "invalid external load span")
    print(f"{sum(good)}/{len(good)} checks passed")
    return 0 if all(good) else 1


if __name__ == "__main__":
    raise SystemExit(main())
