#!/usr/bin/env python3
"""Compile and execute a restored Occam route on Linux or a checked EM host."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pty
import resource
import select
import shutil
import subprocess
import sys
import termios
import time

from occam_runtime_evidence import verify_receipt

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"linux386": ("i386", "ncg"), "linux68k": ("m68k", "ncg"),
           "linuxmips": ("mipsel", "mcg"), "linuxppc": ("ppc", "ncg"),
           "em22": (None, None), "em24": (None, None), "em44": (None, None), "emvm": (None, None)}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, *, env=None, data=None, stdin=None, cwd=ROOT, success=True):
    result = subprocess.run(command, cwd=cwd, env=env, input=data, stdin=stdin,
                            capture_output=True, timeout=30)
    if success and result.returncode:
        raise RuntimeError(f"{command!r} exited {result.returncode}:\n"
                           + result.stderr.decode(errors="replace"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--target", choices=TARGETS, default="linux386")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/occam-runtime")
    parser.add_argument("--em-int", type=Path, help="full checked EM interpreter")
    parser.add_argument("--emvm-host", type=Path, help="compact interpreter with real host I/O")
    for architecture, _ in TARGETS.values():
        if architecture:
            parser.add_argument("--qemu-" + architecture, default="qemu-" + architecture)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    # A failed rerun must not leave the preceding run's success receipt.
    (output / "qualification.json").unlink(missing_ok=True)
    (output / "sources").mkdir(exist_ok=True)
    env = dict(os.environ, ACKDIR=str(staging))
    architecture, backend = TARGETS[args.target]
    is_em = architecture is None
    full_em = args.target in ("em22", "em24", "em44")
    if args.target == "emvm":
        if not args.emvm_host:
            parser.error("emvm Occam requires --emvm-host, not the UART-only runner")
        qemu = str(args.emvm_host.resolve())
        qemu_name = "compact interpreter with real host I/O"
        if not Path(qemu).is_file():
            raise RuntimeError(f"missing interpreter: {qemu}")
    elif is_em:
        qemu = str((args.em_int or staging / "lib/ack/em_int").resolve())
        qemu_name = "full checked EM interpreter"
        if not Path(qemu).is_file():
            raise RuntimeError(f"missing interpreter: {qemu}")
    else:
        qemu_name = getattr(args, "qemu_" + architecture)
        qemu = shutil.which(qemu_name)
        if qemu is None:
            raise RuntimeError(f"missing emulator: {qemu_name}")
    results = []
    compilations = {}

    def observe(process):
        return {"command": list(process.args), "returncode": process.returncode,
                "stdout_hex": process.stdout.hex(), "stderr_hex": process.stderr.hex()}

    def remember_compile(name, source, opt, binary, compiled):
        source_file = f"sources/{name}-O{opt}{source.suffix}"
        shutil.copyfile(source, output / source_file)
        observation = {"source_file": source_file, "source_sha256": sha256(source),
                       "compile": observe(compiled)}
        compilations[binary.name] = observation
        return observation

    def compile_source(name, source, opt, *, diagnostic=None):
        binary = output / f"{name}-O{opt}.exe"
        binary.unlink(missing_ok=True)
        compiled = run([str(staging / "bin/ack"), "-m" + args.target, f"-O{opt}",
                        "-o", str(binary), str(source)], env=env, cwd=output,
                       success=diagnostic is None)
        observation = remember_compile(name, source, opt, binary, compiled)
        if diagnostic is not None:
            if not 0 < compiled.returncode < 128 or diagnostic not in compiled.stderr:
                raise RuntimeError(f"{name}/O{opt}: wrong compiler failure {compiled!r}")
            results.append({"case": name, "optimization": opt,
                            "kind": "compile-rejection", "returncode": compiled.returncode,
                            "diagnostic": diagnostic.decode(), **observation})
            print(f"PASS reject {name} O{opt}")
        return binary, compiled

    def record(name, source, opt, binary, actual, *, kind="execution", **extra):
        if full_em:
            import re
            log = (output / "int.mess").read_bytes()
            warnings = [int(x) for x in re.findall(rb"^\(Warning (\d+),", log, re.M)]
            # The legacy coroutine adapter deliberately copies saved frame
            # bytes into/out of heap storage and walks across stack frames.
            # Preserve those shadow diagnostics; uninitialized reads, traps,
            # unbalanced returns and all other warning classes fail the gate.
            allowed = {5, 43, 64, 71, 72, 93, 94}
            if kind != "runtime-rejection" and any(w not in allowed for w in warnings):
                raise RuntimeError(f"{name}/O{opt}: unexpected interpreter warnings: {warnings}")
            log_name = f"{name}-O{opt}.int.mess"
            (output / log_name).write_bytes(log)
            extra.update(interpreter_log=log_name, interpreter_log_sha256=hashlib.sha256(log).hexdigest(),
                         interpreter_warnings=warnings, allowed_warnings=sorted(allowed))
        results.append({"case": name, "optimization": opt, "kind": kind,
                        "source": str(source.relative_to(ROOT)),
                        **compilations[binary.name], "binary": binary.name,
                        "binary_bytes": binary.stat().st_size,
                        "binary_sha256": sha256(binary),
                        **observe(actual),
                        **extra})
        print(f"PASS {name} O{opt}")

    cases = [
        ("hello", "tests/occam/hello.ocm", b"", b"ACK\n"),
        ("byte-width", "tests/occam/byte-width.ocm", b"", b"BYTE\n"),
        ("use_prnt", "lang/occam/test/use_prnt.ocm", b"",
         b"philosopher 2048 eats ice\nphil.                65536 also\n"
         b"10 times 10 makes 100\n"),
        ("copy", "lang/occam/test/copy.ocm", b"Occam channels\n\x00\xff",
         b"Occam channels\n\x00\xff"),
        ("integers", "tests/occam/integers.ocm", b"",
         b"65536\n-70000\n2147483647\n-2147483648\n"),
        ("channels", "tests/occam/channels.ocm", b"", b"100000\nABCD\n"),
        ("arrays", "tests/occam/arrays.ocm", b"",
         b"separate strings\nadjacent strings\nabcd\nc\n"),
        ("files", "tests/occam/files.ocm", b"", b"A\n"),
        ("matmul", "lang/occam/test/matmul.ocm", b"2 1 2 3 4 5 6 7 8\n",
         b"n?\nA?\nx?\nk?\ny[0]=   24\ny[1]=   47\n"),
        ("xxtoy", "lang/occam/test/xxtoy.ocm", b"a" * 32 + b"X\n", b"fX\n"),
    ]
    if args.target == "emvm":
        cases.append(("clock", "tests/occam/clock.ocm", b"", b"CLOCK\n"))
    for opt in (0, 1):
        if args.target == "linuxppc":
            source = ROOT / "tests/ppc/narrow-store.e"
            for negative in (False, True):
                name = "narrow-store-negative-" + str(int(negative))
                binary = output / f"{name}-O{opt}.exe"
                binary.unlink(missing_ok=True)
                compiled = run([str(staging / "bin/ack"), "-m" + args.target, f"-O{opt}",
                     "-.c", "-DWRONG_EXPECTATION=" + str(int(negative)),
                     "-o", str(binary), str(source)], env=env, cwd=output)
                remember_compile(name, source, opt, binary, compiled)
                actual = run([qemu, str(binary)], cwd=output, success=False)
                if actual.returncode != (71 if negative else 0) or actual.stdout or actual.stderr:
                    raise RuntimeError(f"{name}/O{opt}: narrow-store mismatch: {actual!r}")
                record(name, source, opt, binary, actual, kind="narrow-store",
                       negative_control=negative, expected_returncode=71 if negative else 0)
        if args.target == "linux68k":
            source = ROOT / "tests/occam/range-abi.e"
            for negative in (False, True):
                name = "range-abi-negative-" + str(int(negative))
                binary = output / f"{name}-O{opt}.exe"
                binary.unlink(missing_ok=True)
                compiled = run([str(staging / "bin/ack"), "-m" + args.target, f"-O{opt}",
                     "-.c",
                     "-DWRONG_EXPECTATION=" + str(int(negative)), "-o", str(binary), str(source)],
                    env=env, cwd=output)
                remember_compile(name, source, opt, binary, compiled)
                actual = run([qemu, str(binary)], cwd=output, success=False)
                if actual.returncode != (71 if negative else 0) or actual.stdout or actual.stderr:
                    raise RuntimeError(f"{name}/O{opt}: range-check ABI mismatch: {actual!r}")
                record(name, source, opt, binary, actual, kind="range-check-abi",
                       negative_control=negative, expected_returncode=71 if negative else 0)
        for name, source_name, data, expected in cases:
            source = ROOT / source_name
            extra = {}
            if name == "files":
                (output / "occam-roundtrip.bin").unlink(missing_ok=True)
                (output / f"files-O{opt}.roundtrip.bin").unlink(missing_ok=True)
            binary, compiled = compile_source(name, source, opt)
            actual = run([qemu, str(binary)], data=data, cwd=output)
            if actual.stdout != expected or actual.stderr:
                raise RuntimeError(f"{name}/O{opt}: output mismatch: {actual!r}")
            if name == "files":
                file = output / "occam-roundtrip.bin"
                if file.read_bytes() != b"\x00\xffA\n":
                    raise RuntimeError("file roundtrip bytes differ")
                retained = output / f"files-O{opt}.roundtrip.bin"
                file.rename(retained)
                extra["file_output"] = {"path": retained.name, "bytes": retained.stat().st_size,
                                        "sha256": sha256(retained)}
            record(name, source, opt, binary, actual,
                   input_sha256=hashlib.sha256(data).hexdigest(),
                   compile_stderr=compiled.stderr.decode(), **extra)

        for name, diagnostic in [("bounds", b"array bound error"),
                                 ("deadlock", b"DEADLOCK")]:
            source = ROOT / f"tests/occam/{name}.ocm"
            binary, _ = compile_source(name, source, opt)
            actual = run([qemu, str(binary)], cwd=output, success=False)
            if actual.returncode not in (-6, 134) or diagnostic not in actual.stderr:
                raise RuntimeError(f"{name}/O{opt}: wrong runtime failure: {actual!r}")
            record(name, source, opt, binary, actual, kind="runtime-rejection",
                   diagnostic=diagnostic.decode())

        # Keep the writer open and empty: the first ALT guard must report not
        # ready, allowing the communicating Occam process to make progress.
        source = ROOT / "tests/occam/alt-input.ocm"
        binary, _ = compile_source("alt-input", source, opt)
        for nonblocking in (False, True):
            reader, writer = os.pipe()
            try:
                os.set_blocking(reader, not nonblocking)
                original = fcntl.fcntl(reader, fcntl.F_GETFL)
                actual = run([qemu, str(binary)], stdin=reader, cwd=output)
                if actual.stdout != b"ready\n" or actual.stderr:
                    raise RuntimeError(f"file ALT did not yield: {actual!r}")
                if fcntl.fcntl(reader, fcntl.F_GETFL) != original:
                    raise RuntimeError("file ALT changed inherited descriptor flags")
                record(f"alt-input-nonblock-{nonblocking}", source, opt, binary,
                       actual, descriptor_flags_preserved=True)
            finally:
                os.close(reader)
                os.close(writer)

        source = ROOT / "tests/occam/terminal.ocm"
        binary, _ = compile_source("terminal", source, opt)
        master, slave = pty.openpty()
        process = subprocess.Popen([qemu, str(binary)], stdin=slave, stdout=slave,
                                   stderr=subprocess.PIPE, cwd=output)
        try:
            deadline = time.monotonic() + 5
            while termios.tcgetattr(slave)[3] & (termios.ICANON | termios.ECHO):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Occam RAW did not enter cbreak mode")
                time.sleep(0.01)
            raw_attributes = termios.tcgetattr(slave)
            if (not raw_attributes[3] & termios.ISIG
                    or raw_attributes[0] & termios.ICRNL
                    or raw_attributes[1] & termios.ONLCR
                    or raw_attributes[6][termios.VMIN] not in (1, b"\x01")
                    or raw_attributes[6][termios.VTIME] not in (0, b"\x00")):
                raise RuntimeError("Occam RAW did not preserve signals and configure byte input")
            os.write(master, b"Q")
            _, stderr = process.communicate(timeout=10)
            attributes = termios.tcgetattr(slave)
            if attributes[3] & (termios.ICANON | termios.ECHO) != (termios.ICANON | termios.ECHO):
                raise RuntimeError("Occam TEXT did not restore canonical echo mode")
            if (not attributes[0] & termios.ICRNL or not attributes[1] & termios.ONLCR):
                raise RuntimeError("Occam TEXT did not restore newline translation")
            data = b""
            while select.select([master], [], [], 0.1)[0]:
                data += os.read(master, 4096)
            if process.returncode or stderr or data != b"Q\r\n":
                raise RuntimeError(f"terminal result differs: {process.returncode}, {data!r}, {stderr!r}")
            actual = subprocess.CompletedProcess(process.args, process.returncode, data, stderr)
            record("terminal", source, opt, binary, actual, raw_and_text_verified=True)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            os.close(master)
            os.close(slave)

        negative_sources = [
            ("syntax", "output ! (\n", b"syntax error"),
            ("remainder-zero", "output ! (3\\0)\n", b"division by zero"),
            ("shift-range", "output ! (1 << 32)\n", b"shift count"),
            ("long-string", 'output ! "' + "x" * 256 + '"\n', b"exceeds 255"),
            ("combined-string", 'output ! "' + "x" * 200 + '" "' + "y" * 100 + '"\n',
             b"combined string literal"),
            ("large-array", "var oversized[#7fffffff]:\nskip\n", b"local storage exceeds"),
            ("unsupported-port", "PORT\n", b"syntax error"),
        ]
        for name, text, diagnostic in negative_sources:
            source = output / f"reject-{name}.ocm"
            source.write_text(text)
            compile_source(name, source, opt, diagnostic=diagnostic)

    sources = [ROOT / p for p in ("build.py", "plat/build.py", "lib/descr/fe",
                                  "scripts/test-occam-runtime.py", "scripts/occam_runtime_evidence.py")]
    sources += list((ROOT / "h").glob("ocm_*.h"))
    if args.target == "linuxmips":
        sources += [ROOT / p for p in ("mach/proto/mcg/parse_em.c", "mach/proto/mcg/procedure.h",
            "mach/proto/mcg/pass_prologueepilogue.c", "mach/mips/mcg/table", "mach/mips/mcg/platform.c")]
    if args.target == "linux68k":
        sources += [ROOT / p for p in ("plat/linux68k/build.py", "mach/m68020/ncg/table",
                                      "mach/m68020/libem/rck.s")]
    for directory in ("lang/occam/comp", "lang/occam/lib", "lang/occam/headers", "tests/occam"):
        sources += [p for p in (ROOT / directory).iterdir() if p.is_file()]
    stage_files = ["bin/ack", "lib/ack/em_occam", "lib/ack/cpp.ansi",
                   "lib/ack/em_opt", "share/ack/descr/fe", f"share/ack/descr/{args.target}"]
    if is_em:
        stage_files += ["lib/ack/em_ass", "lib/ack/em_encode"]
        stage_files += [f"share/ack/{args.target}/{name}" for name in
                        ("liboccam.a", "libc.a", "libsys.a", "libend.a", "c-ansi.m")]
        stage_files += (["share/ack/em/include/ack/fcntl.h", "share/ack/em/include/em_mon.h"]
                        if full_em else ["share/ack/emvm/include/ack/fcntl.h"])
        sources += [ROOT / p for p in ("h/em_mon.h", "plat/em/libsys/fcntl.c",
                    "plat/em/libsys/_fcntl.e", "plat/em/libsys/open.c", "plat/em/libsys/_open.e")]
        sources += [p for p in (ROOT / "modules/src/em_hostio").iterdir() if p.is_file()]
        if full_em:
            sources += [ROOT / p for p in ("util/int/m_hostio.c", "util/int/moncalls.c", "util/int/m_ioctl.c")]
        else:
            sources += [p for p in (ROOT / "util/emvm").iterdir() if p.is_file()]
    else:
        stage_files += ["bin/aelflod", "lib/ack/em_led", f"lib/ack/{args.target}/{backend}",
                       f"lib/ack/{args.target}/as"]
        if args.target in ("linuxmips", "linuxppc"):
            stage_files.append(f"lib/ack/{args.target}/top")
        stage_files += [f"share/ack/{args.target}/{name}" for name in
                        ("liboccam.a", "libc.a", "libem.a", "libsys.a", "libend.a", "boot.o", "c-ansi.o")]
    stage_files += [f"share/ack/include/occam/{name}.ocm" for name in ("dec", "printd", "prints")]
    receipt = {
        "retained_evidence_version": 1,
        "scope": f"native ACK Occam compile/link and {qemu_name} execution for {args.target}",
        "target": args.target,
        "compiler_path": str(staging / "bin/ack"),
        "emulator_path": qemu,
        "source_root": str(ROOT),
        "output_root": str(output),
        "revision": run(["git", "rev-parse", "HEAD"]).stdout.decode().strip(),
        "worktree_dirty": bool(run(["git", "status", "--porcelain"]).stdout),
        "source_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in sorted(sources)},
        "stage_sha256": {p: sha256(staging / p) for p in stage_files},
        "emulator": qemu_name if is_em else run([qemu, "--version"]).stdout.decode().splitlines()[0],
        "emulator_sha256": sha256(Path(qemu)),
        "results": results,
    }
    verify_receipt(output, source_root=ROOT, receipt=receipt)
    (output / "qualification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{len(results)} Occam controls passed")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
