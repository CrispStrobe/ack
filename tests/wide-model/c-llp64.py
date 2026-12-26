#!/usr/bin/env python3
"""Check ACK LLP64 compact EM and a bounded high-stack execution witness."""

import argparse
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURE = HERE / "c-llp64.c"
EXEC_FIXTURE = HERE / "c-llp64-run.c"
HEADERS = ROOT / "lang/cem/libcc.ansi/headers"


def require(ok, detail):
    if not ok:
        raise AssertionError(detail)


def check_em(text):
    require(re.findall(r"^ mes 2,[^\n]+", text, re.M) == [" mes 2,4,8"],
            "expected one 4/8 EM size message")
    procedures = {name: body for name, body in re.findall(
        r"^ pro \$(\w+),[^\n]*\n(.*?)^ end [^\n]+", text, re.M | re.S)}

    def body(name):
        require(name in procedures, f"missing {name}")
        return "\n".join(line.strip() for line in procedures[name].splitlines()) + "\n"

    def sequence(name, pattern):
        require(re.search(pattern, body(name), re.M), f"{name}: wrong emitted operands\n{body(name)}")

    def load_i8(value):
        return rf"(\.\d+)\nrom {value}I8\nlae \1\nloi 8\n"

    for name, operation in (("add_index", "ads 8"), ("subtract_index", "ngi 8\nads 8")):
        sequence(name, r"^lol 8\nloc 4\nloc 8\ncii\n" + load_i8(4)
                 + r"mli 8\n" + operation + r"\n")
    sequence("add_positive", "^" + load_i8(4294967300) + r"ads 8\n")
    sequence("add_negative", "^" + load_i8(-4294967300) + r"ads 8\n")
    # Always exact: a shift divides it by the size of an element.
    sequence("distance", r"^ldl 0\nldl 8\nsbs 8\nloc 2\nsri 8\n")
    for name in ("pointer_bits", "from_bits"):
        sequence(name, r"^ldl 0\nbra \*\d+\n")
    sequence("member_offset", "^" + load_i8(8) + r"bra \*\d+\n")
    for name in procedures:
        require(re.findall(r"^ret \d+$", body(name), re.M) == ["ret 8"],
                f"{name}: expected an 8-byte return")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--cemcom", type=Path, help="use a locally built cemcom through a private stage overlay")
    parser.add_argument("--workdir", type=Path, default=ROOT / ".obj/c-llp64")
    args = parser.parse_args()
    base = args.staging.resolve()
    for tool in ("bin/ack", "lib/ack/cpp.ansi", "lib/ack/em_decode", "lib/ack/em_cemcom.ansi",
                 "lib/ack/em_opt", "lib/ack/em_encode", "lib/ack/em_ass", "lib/ack/em_int"):
        if not os.access(base / tool, os.X_OK):
            parser.error(f"missing staged executable: {base / tool}")
    if args.cemcom and not os.access(args.cemcom, os.X_OK):
        parser.error(f"missing cemcom executable: {args.cemcom}")
    args.workdir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="probe-", dir=args.workdir.resolve()))
    print(f"Artifacts and exact command log: {work}", flush=True)
    stage = base
    if args.cemcom:
        stage = work / "stage"
        (stage / "lib/ack").mkdir(parents=True)
        for name in ("bin", "share"):
            (stage / name).symlink_to(base / name, target_is_directory=True)
        for tool in (base / "lib/ack").iterdir():
            target = args.cemcom.resolve() if tool.name == "em_cemcom.ansi" else tool
            (stage / "lib/ack" / tool.name).symlink_to(target)

    env = dict(os.environ, ACKDIR=str(stage), TMPDIR=str(work))
    env.pop("ACKFE", None)

    def run(label, *command, binary=False):
        with (work / "commands.log").open("a") as log:
            log.write("env -u ACKFE " + shlex.join((f"ACKDIR={stage}", f"TMPDIR={work}",
                                                  *map(str, command))) + "\n")
        result = subprocess.run(command, cwd=work, env=env, capture_output=True,
                                text=not binary, timeout=30)
        for name, data in (("stdout", result.stdout), ("stderr", result.stderr)):
            path = work / f"{label}.{name}"
            if isinstance(data, bytes):
                path.write_bytes(data)
            else:
                path.write_text(data)
        return result

    def build(label, *command):
        result = run(label, *command)
        require(result.returncode == 0, f"{label}: exit {result.returncode}\n{result.stderr}")
        return result.stdout + result.stderr

    try:
        clang = shutil.which("clang")
        if clang:
            build("clang-windows", clang, "--target=x86_64-pc-windows-msvc", "-ffreestanding",
                  "-std=c99", "-pedantic-errors", "-Wall", "-Wextra", "-Werror",
                  "-DWINDOWS_ORACLE", "-fsyntax-only", FIXTURE)
            print("PASS Clang Windows LLP64 widths and signedness (header-free cross-target oracle)")
        else:
            print("SKIP Clang Windows oracle: clang not found")

        tools = stage / "lib/ack"
        # Without any matching signed integral type the compiler must still refuse 4/8.
        negative = run("no-long-long", tools / "em_cemcom.ansi", "-Vw4.4i4.4l4.4p8.8",
                       "-L", FIXTURE, "unsupported.k")
        require(negative.returncode == 1 and "pointer size incompatible with any integral size" in negative.stderr,
                f"no-long-long control did not refuse the model: {negative.stderr}")
        print("PASS 4/8 control: no matching integer type without -Vq8.8")

        compile_args = (stage / "bin/ack", "-v", "-v", f"-m{HERE / 'c-llp64.descr'}",
                        f"-I{HEADERS}", "-c.k")
        trace = build("ack-llp64", *compile_args, FIXTURE, "-o", "llp64.k")
        require("loses accuracy" not in trace, f"precision loss compiling LLP64 fixture:\n{trace}")
        require({"-D_EM_WSIZE=4", "-D_EM_LSIZE=4", "-D_EM_LLSIZE=8", "-D_EM_PSIZE=8",
                 "-Vw4.4i4.4p8.8f4.4s2.2l4.4d8.4x8.4", "-Vq8.8"} <= set(trace.split()),
                f"unexpected CPP/cemcom model in ACK trace: {trace}")
        build("decode", tools / "em_decode", "llp64.k", "llp64.em")
        check_em((work / "llp64.em").read_text())
        print("PASS ACK LLP64 headers and 4/8 EM: signed indices, pointer difference and casts")

        build("ack-llp64-run", *compile_args, EXEC_FIXTURE, "-o", "indexed.k")
        # Remove the compiler's unreachable return continuation, not the call under test.
        opt = run("indexed-opt", tools / "em_opt", "-m10", "indexed.k", binary=True)
        require(opt.returncode == 0, f"indexed-opt: {opt.stderr}")
        (work / "indexed.m").write_bytes(opt.stdout)
        build("indexed-decode", tools / "em_decode", "indexed.m", "indexed.em")
        decoded = {line.strip() for line in (work / "indexed.em").read_text().splitlines()}
        require({"mes 2,4,8", "cii", "mli 8", "ads 8", "ret 8"} <= decoded,
                "indexed: expected wide signed indexing and an eight-byte result after em_opt")

        vm = tools / "em_int"
        cases = (("positive", -8, 1, 71), ("negative", -4, -1, 23),
                 ("truncated", -8, 1, None))
        for label, base_local, index, status in cases:
            # Negative control: replace only the returned pointer's high word.
            truncate = " stl -12\n asp 4\n loc 0\n lol -12\n" if status is None else ""
            (work / f"{label}.e").write_text(
                " mes 2,4,8\n exp $_m_a_i_n\n pro $_m_a_i_n,12\n"
                " loc 23\n stl -8\n loc 71\n stl -4\n"
                f" loc {index}\n lal {base_local}\n cal $indexed\n asp 12\n lfr 8\n"
                f"{truncate} loi 4\n ret 4\n end 12\n", encoding="ascii")
            build(f"{label}-encode", tools / "em_encode", f"{label}.e", f"{label}.k")
            build(f"{label}-link", tools / "em_ass", "--wide", "-o", f"{label}.out",
                  f"{label}.k", "indexed.m")
            result = run(f"{label}-bounded", vm, "--wide-shared", f"{label}.out")
            if status is None:
                require(result.returncode == 1 and not result.stdout
                        and "unbacked indirect load" in result.stderr,
                        f"{label}: expected guarded dereference failure, got {result}")
                print("PASS bounded LLP64 truncated return refused on dereference")
                continue
            require((result.returncode, result.stdout, result.stderr) == (status, "", ""),
                    f"{label}: expected silent exit {status}, got {result.returncode}, "
                    f"stdout={result.stdout!r} stderr={result.stderr!r}")
            rejected = run(f"{label}-default", vm, f"{label}.out")
            require(rejected.returncode == 1 and "Bad pointersize in loadfile" in rejected.stderr,
                    f"{label}: default VM did not refuse 4/8: {rejected.stderr}")
            print(f"PASS bounded LLP64 {label} index: exit {status}; default VM refused image")
    except AssertionError as error:
        print(f"FAIL {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
