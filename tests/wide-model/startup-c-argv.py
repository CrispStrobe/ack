#!/usr/bin/env python3
"""Run an ACK C main with the bounded EM44W argv shim and test the SIM prologue."""

import argparse
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def program(body, locals_=0, word=4, pointer=8):
    return (f" mes 2,{word},{pointer}\n exp $_m_a_i_n\n pro $_m_a_i_n,{locals_}\n"
            f"{body} end {locals_}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=ROOT / ".obj/w2/staging")
    parser.add_argument("--em-int", type=Path, help="override the staged interpreter")
    parser.add_argument("--workdir", type=Path, default=ROOT / ".obj/startup-c-argv")
    opts = parser.parse_args()
    stage = opts.staging.resolve()
    tools = stage / "lib/ack"
    ack = stage / "bin/ack"
    runner = opts.em_int.resolve() if opts.em_int else tools / "em_int"
    for required in (runner, ack, *(tools / name for name in ("em_encode", "em_decode", "em_ass"))):
        if not required.is_file():
            print(f"SKIP missing {required}")
            return 77
    work = opts.workdir.resolve()
    work.mkdir(parents=True, exist_ok=True)

    def build(*command, env=None):
        subprocess.run(command, cwd=work, env=env, check=True, timeout=30)

    def encode(name, source):
        (work / f"{name}.em").write_text(source, encoding="ascii")
        build(tools / "em_encode", f"{name}.em", f"{name}.k")

    def assemble(name, *modules, wide=True):
        flags = ("--wide",) if wide else ()
        build(tools / "em_ass", *flags, "-o", f"{name}.out", *modules)
        return f"{name}.out"

    # The ACK front end emits $main. em_ass wants $_m_a_i_n; this test-only
    # entry forwards argc (4 bytes), argv (8), but not the empty envp (8).
    # Nothing in the compiler-produced module is renamed or rewritten.
    argv_forward = " ldl 4\n lol 0\n cal $main\n asp 12\n lfr 4\n ret 4\n"
    encode("entry", program(argv_forward))
    (work / "argv.c").write_bytes((HERE / "startup-c-argv.c").read_bytes())
    build(ack, "-mem44", "-Vl8.8p8.8", "-O", "-c.m", "argv.c", "-o", "argv.m",
          env={"ACKDIR": str(stage), "PATH": "/usr/bin:/bin"})
    build(tools / "em_decode", "argv.m", "argv-compiled.em")
    emitted = (work / "argv-compiled.em").read_text(encoding="ascii").splitlines()
    if not {" mes 2,4,8", " exp $main", " loi 8", " loi 1", " adi 4"}.issubset(emitted):
        raise ValueError("unexpected ACK compact EM; inspect argv-compiled.em")
    image = assemble("argv", "entry.k", "argv.m")

    results = []

    def check(label, args, status, diagnostic=""):
        run = subprocess.run(["em_int", *args], executable=runner, cwd=work,
                             capture_output=True, text=True, timeout=10)
        ok = (run.returncode == status and not run.stdout
              and (diagnostic in run.stderr if diagnostic else not run.stderr)
              and not (work / "int.core").exists())
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {label}: exit {run.returncode}, "
              f"stdout {run.stdout!r}, stderr {run.stderr.strip()!r}")

    shared = "--wide-shared"
    check("ACK C argc=2 plus argv[1][0]='a'", (shared, image, "alpha"), 99)
    check("ACK C changed argc only", (shared, image, "alpha", "extra"), 100)
    check("ACK C changed argv[1][0] only", (shared, image, "zebra"), 124)
    check("ACK C supplied empty string", (shared, image, ""), 2)
    check("default interpreter refuses ACK C wide image", (image,), 1,
          "Bad pointersize in loadfile")

    # Hand-assembled tests isolate the newly admitted instruction forms
    # from the C emitter, argv vector writer and entry shim.
    def single(name, body, status, diagnostic="", locals_=0):
        encode(name, program(body, locals_))
        check(name, (shared, assemble(name, f"{name}.k")), status, diagnostic)

    single("loi8-high-stack-pointer",
           " loc 47\n stl -12\n lal -12\n sdl -8\n lal -8\n loi 8\n loi 4\n ret 4\n", 47,
           locals_=12)
    # &local + 64 is the exclusive stack top: 4 local + 40 RSB + 20 args.
    single("loi8-exact-stack-span", " lal -4\n adp 56\n loi 8\n loi 4\n ret 4\n", 0,
           locals_=4)  # envp followed by the low word of its null terminator
    single("loi8-crosses-stack-end", " lal -4\n adp 60\n loi 8\n ret 4\n", 1,
           "unbacked indirect load", locals_=4)
    single("loi1-exact-stack-span", " lal -4\n adp 63\n loi 1\n ret 4\n", 0, locals_=4)
    single("loi1-past-stack-end", " lal -4\n adp 64\n loi 1\n ret 4\n", 1,
           "unbacked indirect load", locals_=4)
    single("loi1-zero-extends-unaligned-byte",
           " loc 42496\n stl -4\n lal -4\n adp 1\n loi 1\n loc 166\n bne *1\n"
           " loc 42\n ret 4\n1\n loc 90\n ret 4\n", 42, locals_=4)
    single("loi8-needs-pointer", " loc 0\n loi 8\n ret 4\n", 1, "insufficient operand bytes")
    single("adi4-word-addition", " loc -1\n loc 299\n adi 4\n loc 298\n bne *1\n"
           " loc 42\n ret 4\n1\n loc 90\n ret 4\n", 42)
    single("adi4-needs-two-words", " loc 0\n adi 4\n ret 4\n", 1, "insufficient operand bytes")
    single("adi8-still-refused", " adi 8\n ret 4\n", 1, "unsupported ADI width")

    # Use the literal prefix of the real ACK startup, without the later
    # environ or exit code. The rest of the entry is still a test-only shim.
    head = (ROOT / "lang/cem/libcc.ansi/head_ac.e").read_text(encoding="ascii")
    prefix = head.split(" pro $_m_a_i_n,0\n", 1)[1].split(" lal ", 1)[0]
    prefix = "".join(line.split(";", 1)[0].rstrip() + "\n" for line in prefix.splitlines())
    if prefix != " loc 1336\n sim\n":
        raise ValueError("unexpected ACK startup prologue; inspect head_ac.e")
    encode("prologue-argv", program(prefix + argv_forward))
    check("ACK startup SIM prefix + C argv shim",
          (shared, assemble("prologue-argv", "prologue-argv.k", "argv.m"), "alpha"), 99)

    # Read back the entire guest word; a no-op SIM cannot pass. Updating
    # the mask again detects an OR instead of replacement. With a balanced
    # return, leaving the SIM operand on the stack cannot pass either.
    def mask_probe(word, success, failure):
        return (" lim\n loc 0\n bne *1\n" + prefix + " lim\n loc 1336\n bne *1\n"
                " loc 8\n sim\n lim\n loc 8\n bne *1\n loc 0\n sim\n lim\n loc 0\n bne *1\n"
                f" loc {success}\n ret {word}\n1\n loc {failure}\n ret {word}\n")

    single("sim-set-replace-clear", mask_probe(4, 42, 90), 42)
    for w, p in ((2, 2), (2, 4), (4, 4)):
        name = f"sim-narrow-{w}{p}"
        # Legacy entry exit convention reads the most significant result byte.
        encode(name, program(mask_probe(w, 42 << (8 * (w - 1)), 90 << (8 * (w - 1))),
                             word=w, pointer=p))
        check(name, (assemble(name, f"{name}.k", wide=False),), 42)

    single("sim-needs-word", " sim\n loc 0\n ret 4\n", 1, "insufficient operand bytes")
    single("sim-refuses-other-trap-bits", " loc 64\n sim\n loc 0\n ret 4\n", 1,
           "unsupported SIM mask")
    single("sim-refuses-high-word-bits", " loc 66872\n sim\n loc 0\n ret 4\n", 1,
           "unsupported SIM mask")
    print(f"{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())