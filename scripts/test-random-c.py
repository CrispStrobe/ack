#!/usr/bin/env python3
"""Compare ACK with GCC on random C programs.

    test-random-c.py --staging .obj/staging [--platform linux386 ...]
                     [--first 1] [--count 40] [--jobs 4]

tests/random-c/generate.py writes the programs. Those for 32-bit targets are
compared with gcc -m32, those for the ATmega328P with avr-gcc in avr8js. The
Cortex-M boards run in qemu-system-arm; they are only tested when named.
tests/random-c/generate64.py writes programs with long long for the targets that
have it, and tests/random-c/generate-calls.py programs that call functions with
many kinds of arguments; they are compared with the host's gcc, and so are those
of tests/random-c/generate-mixed.py: conversions between all types of numbers,
setjmp() and longjmp(), switches and structs, without long long for the targets that do not have it.
Each is built at every level in --levels. The reference is built twice, at -O0 and
-O2; a program on which the two differ is not used. Programs that fail are kept
in --output, with the command to repeat them. A seed always gives the same
program.
"""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests/random-c"
RUNNERS = {
    "linux386": "qemu-i386",
    "linuxarm": "qemu-arm",
    "linuxmips": "qemu-mipsel",
    "linuxppc": "qemu-ppc",
    "linux68k": "qemu-m68k",
    "atmega328p": "node",
    "mps2an385": "qemu-system-arm",
    "microbit1": "qemu-system-arm",
}
# Cortex-M3 and Cortex-M0; the other Cortex-M platforms have the same compiler.
BOARDS = {"mps2an385": "mps2-an385", "microbit1": "microbit"}
COMMON = ["-fwrapv", "-fno-strict-aliasing", "-w", f"-I{SOURCE}"]
GCC = ["gcc", "-DREFERENCE", "-m32", "-ffreestanding", "-fno-pic", "-fno-stack-protector",
       "-fno-builtin", "-nostdlib", "-static", *COMMON]
GCC64 = ["gcc", "-DREFERENCE", "-fno-builtin", *COMMON]
AVR_GCC = ["avr-gcc", "-mmcu=atmega328p", *COMMON]

AVR = ("atmega328p",)
LONG_LONG = ("linux386", "linuxarm", "linux68k")
# name, generator, compiler of the reference, platforms
KINDS = [
    ("c", "generate.py", GCC, tuple(p for p in RUNNERS if p not in AVR)),
    ("c64", "generate64.py", GCC64, LONG_LONG),
    ("calls", "generate-calls.py", GCC64, tuple(p for p in RUNNERS if p not in AVR)),
    ("mixed", "generate-mixed.py", GCC64, (*LONG_LONG, *BOARDS)),
    ("mixed32", "generate-mixed.py", GCC64, ("linuxmips", "linuxppc")),
    ("avr", "generate.py", AVR_GCC, AVR),
]


def run(command, timeout, **kwargs):
    """Return (status, output); the status of a timeout is None."""
    try:
        done = subprocess.run([str(c) for c in command], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=timeout, **kwargs)
        return done.returncode, done.stdout
    except subprocess.TimeoutExpired as error:
        return None, error.stdout or b""


class Tester:
    def __init__(self, args):
        self.args = args
        self.staging = args.staging.resolve()
        self.output = args.output.resolve()
        self.avr = [args.node, str(SOURCE / "avr-run.mjs"), str(args.avr8js.resolve())]

    def execute(self, platform, image):
        if platform == "atmega328p":
            return run([*self.avr, image], 60)
        if platform in BOARDS:
            return run(["qemu-system-arm", "-M", BOARDS[platform], "-display", "none",
                        "-monitor", "none", "-serial", "none", "-semihosting-config",
                        "enable=on,target=native", "-kernel", image], 60)
        runner = [] if platform == "linux386" and self.args.native_i386 else [RUNNERS[platform]]
        return run([*runner, image], 30)

    def reference(self, compiler, directory):
        """The expected output, or None if there is no usable reference."""
        avr = compiler is AVR_GCC
        results = []
        for level in ("-O0", "-O2"):
            image = directory / f"reference{level}"
            status, text = run([*compiler, level, "-o", image,
                                directory / "program.c"], 60)
            if status and avr and level == "-O0":
                continue  # too large without optimization
            if any(m in text for m in (b"internal compiler error", b"confused by earlier errors")):
                return None  # a bug of the reference compiler
            if status != 0:
                raise RuntimeError(f"the reference compiler failed: {text.decode()[-600:]}")
            if avr:
                hexfile = image.with_suffix(".hex")
                run(["avr-objcopy", "-O", "ihex", image, hexfile], 20)
                results.append(run([*self.avr, hexfile], 60))
            else:
                results.append(run([image], 10))
        if any(r[0] != 0 for r in results) or len({r[1] for r in results}) != 1:
            return None
        return results[0][1]

    def compare(self, seed, platforms, directory, expected):
        """Return the failures of one program."""
        failures = []
        environment = os.environ | {"ACKDIR": str(self.staging), "TMPDIR": str(directory)}
        for platform in platforms:
            avr = platform in AVR
            for level in self.args.levels:
                image = directory / (f"{platform}-O{level}" + (".hex" if avr else ".bin" if platform in BOARDS else ""))
                command = [self.staging / "bin/ack", f"-m{platform}", f"-O{level}",
                           f"-I{SOURCE}", *(["-DRANDOM_AVR"] if avr else []),
                           *(["-DRANDOM_SMALL"] if platform in BOARDS else []),
                           *self.args.flag, "-o", image, directory / "program.c"]
                status, text = run(command, 120, cwd=directory, env=environment)
                if status != 0:
                    problem = "does not compile"
                else:
                    status, text = self.execute(platform, image)
                    if status == 0 and text == expected:
                        continue
                    problem = "wrong output" if status == 0 else f"exit status {status}"
                failures.append({"seed": seed, "platform": platform, "level": level,
                                 "problem": problem,
                                 "detail": text.decode(errors="replace")[-300:]
                                 if problem != "wrong output" else "",
                                 "command": " ".join(map(str, command))})
        return failures

    def test(self, seed):
        """Return (checks, unusable references, failures)."""
        checks, unusable, failures = 0, [], []
        for name, generator, compiler, supported in KINDS:
            platforms = [p for p in self.args.platform if p in supported]
            if not platforms:
                continue
            directory = self.output / f"{seed}-{name}"
            shutil.rmtree(directory, ignore_errors=True)
            directory.mkdir(parents=True)
            status, text = run([sys.executable, SOURCE / generator, seed, *(["32"] if name == "mixed32" else [])], 30)
            if status != 0:
                raise RuntimeError(f"{generator} {seed} failed: {text.decode()[-600:]}")
            (directory / "program.c").write_bytes(text)
            expected = self.reference(compiler, directory)
            if expected is None:
                unusable.append(name)
                continue
            failed = self.compare(seed, platforms, directory, expected)
            checks += len(platforms) * len(self.args.levels)
            failures += failed
            if not failed:
                shutil.rmtree(directory)
        return checks, unusable, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--platform", action="append", choices=sorted(RUNNERS))
    parser.add_argument("--flag", action="append", default=[],
                        help="one more option for ack, as --flag=-fsomething")
    parser.add_argument("--levels", default="0,1,4", help="optimization levels")
    parser.add_argument("--first", type=int, default=1, help="the first seed")
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    parser.add_argument("--node", default="node")
    parser.add_argument("--avr8js", type=Path, default=ROOT / ".obj/avrjs")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/random-c")
    args = parser.parse_args()
    args.platform = args.platform or [p for p in RUNNERS if p not in AVR and p not in BOARDS]
    args.levels = args.levels.split(",")
    args.native_i386 = shutil.which(RUNNERS["linux386"]) is None

    tools = [RUNNERS[p] for p in args.platform if p != "linux386"]
    tools += ["avr-gcc", "avr-objcopy"] if "atmega328p" in args.platform else []
    tools += ["gcc"] if set(args.platform) != {"atmega328p"} else []
    missing = [t for t in tools if shutil.which(t) is None]
    if missing:
        sys.exit("missing tools: " + ", ".join(missing))

    tester = Tester(args)
    seeds = range(args.first, args.first + args.count)
    checks, unusable, failures = 0, 0, []
    with ThreadPoolExecutor(args.jobs) as pool:
        for seed, (n, bad, failed) in zip(seeds, pool.map(tester.test, seeds)):
            checks += n
            unusable += len(bad)
            for name in bad:
                print(f"seed {seed}: no usable reference for {name}", flush=True)
            for f in failed:
                print(f"FAIL seed {seed} {f['platform']} -O{f['level']}: {f['problem']}\n"
                      f"  {f['command']}\n  {f['detail'].strip()}", flush=True)
            failures += failed
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(
        {"first": args.first, "count": args.count, "platforms": args.platform,
         "levels": args.levels, "checks": checks, "unusableReferences": unusable,
         "failures": failures}, indent=2) + "\n")
    print(f"{args.count} seeds, {checks} checks, {len(failures)} failures, "
          f"{unusable} without a usable reference")
    if unusable * 4 > args.count * 2:
        sys.exit("too many programs without a reference")
    return 1 if failures or not checks else 0


if __name__ == "__main__":
    sys.exit(main())
