#!/usr/bin/env python3
"""Run ACK C with the bounded EM44W argv shim and witness its startup prefix."""

import argparse
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def program(body, locals_=0, word=4, pointer=8, globals_=""):
    return (f" mes 2,{word},{pointer}\n{globals_} exp $_m_a_i_n\n pro $_m_a_i_n,{locals_}\n"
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

    def check(label, args, status, diagnostic="", env=None):
        run = subprocess.run(["em_int", *args], executable=runner, cwd=work,
                             capture_output=True, text=True, timeout=10, env=env)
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

    build(ack, "-mem44", "-Vl8.8p8.8", "-DDYNAMIC_ARGV_INDEX", "-O", "-c.m",
          "argv.c", "-o", "argv-dynamic.m", env={"ACKDIR": str(stage), "PATH": "/usr/bin:/bin"})
    build(tools / "em_decode", "argv-dynamic.m", "argv-dynamic.em")
    dynamic_em = {line.strip() for line in (work / "argv-dynamic.em").read_text(encoding="ascii").splitlines()}
    if not {"cii", "mli 8", "ads 8"}.issubset(dynamic_em):
        raise ValueError("expected ACK to widen and scale the dynamic index")
    dynamic = assemble("argv-dynamic", "entry.k", "argv-dynamic.m")
    check("ACK C dynamic index selects second argument", (shared, dynamic, "\x02", "zebra"), 125)
    check("ACK C changed dynamic index selects first argument", (shared, dynamic, "\x01", "zebra"), 4)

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

    # A signed C array index is widened before the compiler scales it.
    # Compare both words rather than relying on a low-byte exit status.
    for value, high in ((-1, -1), (-2147483648, -1), (2147483647, 0)):
        single(f"cii4-to8-{value}",
               f" loc {value}\n loc 4\n loc 8\n cii\n loc {high}\n loc {value}\n cmp\n"
               " loc 0\n bne *1\n loc 42\n ret 4\n1\n loc 90\n ret 4\n", 42)
    single("cii-refuses-other-widths", " loc 1\n loc 4\n loc 4\n cii\n ret 4\n", 1,
           "unsupported CII widths")
    single("cii-needs-value-and-widths", " loc 4\n loc 8\n cii\n ret 4\n", 1,
           "insufficient operand bytes")

    for value, scale, expected in ((-7, 8, -56), (536870912, 8, 4294967296), (-2147483648, 8, -17179869184)):
        low = (expected + 2**31) % 2**32 - 2**31
        single(f"mli8-index-{value}",
               f" loc {value}\n loc 4\n loc 8\n cii\n loc 0\n loc {scale}\n mli 8\n"
               f" loc {expected >> 32}\n loc {low}\n cmp\n loc 0\n bne *1\n"
               " loc 42\n ret 4\n1\n loc 90\n ret 4\n", 42)
    single("mli8-signed-overflow", " loc 2147483647\n loc -1\n loc 0\n loc 2\n mli 8\n asp 8\n loc 0\n ret 4\n",
           1, "Integer overflow")
    single("mli8-masked-overflow-wraps", " loc 8\n sim\n loc 2147483647\n loc -1\n loc 0\n loc 2\n mli 8\n"
           " loc -1\n loc -2\n cmp\n loc 0\n bne *1\n loc 42\n ret 4\n1\n loc 90\n ret 4\n", 42)
    single("mli8-needs-two-double-words", " loc 0\n loc 2\n mli 8\n ret 4\n", 1,
           "insufficient operand bytes")
    single("mli4-still-refused", " mli 4\n ret 4\n", 1, "unsupported MLI width")

    # Use the literal prefix of the real ACK startup, without the later
    # environ or exit code. The rest of the entry is still a test-only shim.
    head = (ROOT / "lang/cem/libcc.ansi/head_ac.e").read_text(encoding="ascii")
    entry_body = head.split(" pro $_m_a_i_n,0\n", 1)[1]
    raw_prefix = entry_body.split(" lal ", 1)[0]
    prefix = "".join(line.split(";", 1)[0].rstrip() + "\n" for line in raw_prefix.splitlines())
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
    # Use the real parameter forwarding order; substitute a balanced RET
    # only for the runtime exit tail. The C main still observes argc and argv.
    forwarding = entry_body.split("#endif\n#endif\n", 1)[1].split(" cal $exit", 1)[0]
    forwarding = forwarding.replace("_EM_WSIZE+_EM_PSIZE+_EM_PSIZE", "20")
    forwarding = forwarding.replace("_EM_WSIZE+_EM_PSIZE", "12")
    forwarding = forwarding.replace("_EM_PSIZE", "8").replace("_EM_WSIZE", "4")
    if forwarding != (" lal 12\n loi 8\n lal 4\n loi 8\n lal 0\n loi 4\n"
                      " cal $main\n asp 20\n lfr 4\n"):
        raise ValueError("unexpected ACK startup parameter forwarding; inspect head_ac.e")
    envp_check = (" lal 12\n loi 8\n ldl 12\n cmp\n loc 0\n bne *1\n"
                  " lal 12\n loi 8\n loi 8\n loc 0\n loc 0\n cmp\n loc 0\n bne *1\n")
    for name, probe, expected in (
        ("lal-startup-parameters", envp_check, 99),
        ("lal-argv-is-not-envp", envp_check.replace(" lal 12\n", " lal 4\n", 1), 90),
    ):
        encode(name, program(prefix + probe + forwarding + " ret 4\n1\n loc 90\n ret 4\n"))
        linked = assemble(name, f"{name}.k", "argv.m")
        check(name, (shared, linked, "alpha"), expected)
        if name == "lal-startup-parameters":
            check("LAL forwarding with changed argc and argv", (shared, linked, "zebra", "extra"), 125)

    single("lal-refuses-nonparameter-offset", " lal 8\n asp 8\n loc 42\n ret 4\n", 1,
           "invalid startup parameter offset")

    store = entry_body[len(raw_prefix):].split("#ifdef CATCHHANDLER", 1)[0]
    if store != " lal _EM_WSIZE+_EM_PSIZE\n loi _EM_PSIZE\n lae environ\n sti _EM_PSIZE\n":
        raise ValueError("unexpected ACK startup environ store; inspect head_ac.e")

    def environ_probe(word, pointer, case):
        # Slot at the end of the original GDA, adjacent to an unrelated word.
        # The 4/8 fixture need only be word-aligned, not pointer-aligned.
        decl = f"pad\n con 17\ncookie\n con 73\nenviron\n bss {pointer},0,0\n"
        put = store.replace("_EM_WSIZE+_EM_PSIZE", str(word + pointer))
        put = put.replace("_EM_PSIZE", str(pointer))
        expected = f" lal {word + pointer}\n loi {pointer}\n"
        if case == "argv":
            put = put.replace(f" lal {word + pointer}\n", f" lal {word}\n")
        elif case == "high":
            # Startup vectors live low, so independently transport a genuine
            # high stack pointer through the very same store and readback.
            expected = " lal 0\n"
            put = expected + f" lae environ\n sti {pointer}\n"
        elif case == "word-store":
            put = f" loc 73\n lae environ\n sti {word}\n"
        shift = 8 * (word - 1) if case == "narrow" else 0
        ok, bad = 42 << shift, 90 << shift
        body = prefix + put + f" lae environ\n loi {pointer}\n" + expected
        body += " cmp\n loc 0\n bne *1\n"
        if case == "high":
            body += f" lae environ\n loi {pointer}\n loi {word}\n loc 2\n bne *1\n"
        else:
            body += (f" lae environ\n loi {pointer}\n loi {pointer}\n"
                     + " loc 0\n" * (pointer // word) + " cmp\n loc 0\n bne *1\n")
        body += f" lae cookie\n loi {word}\n loc 73\n bne *1\n loc {ok}\n ret {word}\n1\n loc {bad}\n ret {word}\n"
        return program(body, word=word, pointer=pointer, globals_=decl)

    for case, status, diagnostic in (("empty", 42, ""), ("argv", 90, ""), ("high", 42, ""),
                                     ("word-store", 1, "unsupported STI width")):
        name = f"environ-{case}"
        encode(name, environ_probe(4, 8, case))
        # Even with an environment in the host process, the guest vector is empty.
        check(name, (shared, assemble(name, f"{name}.k"), "alpha"), status, diagnostic,
              env={"ACK_STARTUP_TEST": "host-only"})
    for w, p in ((2, 2), (2, 4), (4, 4)):
        name = f"environ-narrow-{w}{p}"
        encode(name, environ_probe(w, p, "narrow"))
        check(name, (assemble(name, f"{name}.k", wide=False), "alpha"), 42, env={})

    print(f"{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())