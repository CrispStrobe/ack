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
import shlex
import shutil
import tempfile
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


def reduce_lines(source, reproduces, budget):
    """Bounded delta debugging. Keep the original program and try large chunks first."""
    lines = source.splitlines(keepends=True)
    parts = 2
    while budget and len(lines) > 1:
        width = (len(lines) + parts - 1) // parts
        for start in range(0, len(lines), width):
            candidate = lines[:start] + lines[start + width:]
            budget -= 1
            if reproduces(b"".join(candidate)):
                lines = candidate
                parts = max(2, parts - 1)
                break
            if not budget:
                break
        else:
            if parts >= len(lines):
                break
            parts = min(len(lines), parts * 2)
    return b"".join(lines)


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
            if status and avr and level == "-O0" and b"overflowed by" in text:
                continue  # too large without optimization
            if any(m in text for m in (b"internal compiler error", b"confused by earlier errors")):
                return None  # a bug of the reference compiler
            if status != 0:
                raise RuntimeError(f"the reference compiler failed: {text.decode()[-600:]}")
            if avr:
                hexfile = image.with_suffix(".hex")
                status, text = run(["avr-objcopy", "-O", "ihex", image, hexfile], 20)
                if status != 0:
                    raise RuntimeError(f"avr-objcopy failed: {text[-600:]!r}")
                results.append(run([*self.avr, hexfile], 60))
            else:
                results.append(run([image], 10))
        if any(r[0] != 0 for r in results) or len({r[1] for r in results}) != 1:
            return None
        return results[0][1]

    def compare(self, seed, platforms, directory, expected, levels):
        """Return the failures of one program."""
        failures = []
        environment = os.environ | {"ACKDIR": str(self.staging), "TMPDIR": str(directory)}
        for platform in platforms:
            avr = platform in AVR
            for level in levels:
                image = directory / (f"{platform}-O{level}" + (".hex" if avr else ".bin" if platform in BOARDS else ""))
                image.unlink(missing_ok=True)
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
                failure = {"seed": seed, "platform": platform, "level": level,
                           "problem": problem, "detail": text.decode(errors="replace")[-300:],
                           "command": shlex.join(map(str, command))}
                if problem == "wrong output":
                    offset = next((i for i, (x, y) in enumerate(zip(expected, text))
                                   if x != y), min(len(expected), len(text)))
                    failure.update(expected=expected.decode(errors="replace"),
                                   actual=text.decode(errors="replace"),
                                   detail=f"byte {offset}: expected {expected[offset:offset+40]!r}, "
                                          f"got {text[offset:offset+40]!r}")
                    (directory / "expected.out").write_bytes(expected)
                    image.with_name(image.name + ".actual").write_bytes(text)
                failures.append(failure)
        return failures

    def minimize(self, directory, compiler, failure, expected):
        # Keep the same oracle and failure bytes. A compiler error or timeout
        # during reduction must never replace a wrong-code regression.
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            work = Path(tmp)

            def reproduces(source):
                (work / "program.c").write_bytes(source)
                try:
                    if self.reference(compiler, work) != expected:
                        return False
                except RuntimeError:
                    return False
                results = self.compare(failure["seed"], [failure["platform"]], work,
                                       expected, [failure["level"]])
                if not results or results[0]["problem"] != "wrong output":
                    return False
                new = next(work.glob("*.actual"))
                return new.read_bytes() == (directory / new.name).read_bytes()

            original = (directory / "program.c").read_bytes()
            reduced = reduce_lines(original, reproduces, self.args.reduce_attempts)
            if len(reduced) < len(original):
                (directory / "reduced.c").write_bytes(reduced)
                failure["reduced"] = str(directory / "reduced.c")

    def replay(self, name, failure):
        # Reports travel between build workers and local checkouts.
        def portable(path):
            path = path.resolve()
            return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path

        platform = failure["platform"]
        command = ["python3", portable(Path(__file__)), "--staging", portable(self.staging),
                   "--generator", name, "--platform", platform,
                   "--first", failure["seed"], "--count", 1, "--jobs", 1,
                   "--levels", failure["level"], "--reduce-attempts", self.args.reduce_attempts,
                   "--output", portable(self.output / "replay")]
        command.extend("--flag=" + flag for flag in self.args.flag)
        if platform in AVR:
            command.extend(["--node", self.args.node, "--avr8js", portable(self.args.avr8js)])
        return shlex.join(map(str, command))

    def test(self, seed):
        """Return checks, unusable references, failures and coverage rows."""
        checks, unusable, failures, coverage = 0, [], [], []
        for name, generator, compiler, supported in KINDS:
            if self.args.generator and self.args.generator != name:
                continue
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
            for platform in platforms:
                coverage.append((name, platform, expected is not None))
            if expected is None:
                unusable.append(name)
                continue
            failed = self.compare(seed, platforms, directory, expected, self.args.levels)
            for failure in failed:
                failure["generator"] = name
                failure["replay"] = self.replay(name, failure)
            checks += len(platforms) * len(self.args.levels)
            failures += failed
            if not failed:
                shutil.rmtree(directory)
        return checks, unusable, failures, coverage


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--platform", action="append", choices=sorted(RUNNERS))
    parser.add_argument("--generator", choices=[kind[0] for kind in KINDS],
                        help="run only this program generator")
    parser.add_argument("--flag", action="append", default=[],
                        help="one more option for ack, as --flag=-fsomething")
    parser.add_argument("--levels", default="0,1,2,3,4", help="optimization levels")
    parser.add_argument("--reduce-attempts", type=int, default=24,
                        help="candidate limit for the first output mismatch per run (0 disables)")
    parser.add_argument("--first", type=int, default=1, help="the first seed")
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    parser.add_argument("--node", default="node")
    parser.add_argument("--avr8js", type=Path, default=ROOT / ".obj/avrjs")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/random-c")
    args = parser.parse_args()
    defaults = [p for p in RUNNERS if p not in AVR and p not in BOARDS]
    if args.generator:
        supported = next(platforms for name, _, _, platforms in KINDS if name == args.generator)
        defaults = [p for p in defaults if p in supported] or list(supported)
        for platform in args.platform or []:
            if platform not in supported:
                parser.error(f"{args.generator} does not support {platform}")
    args.platform = args.platform or defaults
    args.platform = list(dict.fromkeys(args.platform))
    args.levels = list(dict.fromkeys(args.levels.split(",")))
    if any(not level.isdecimal() for level in args.levels):
        parser.error("--levels must be comma-separated optimization levels")
    if args.count < 1 or args.jobs < 1 or args.reduce_attempts < 0:
        parser.error("count and jobs must be positive, reduction budget nonnegative")
    args.native_i386 = shutil.which(RUNNERS["linux386"]) is None

    tools = [RUNNERS[p] for p in args.platform if p != "linux386" and p not in AVR]
    tools += [args.node, "avr-gcc", "avr-objcopy"] if "atmega328p" in args.platform else []
    tools += ["gcc"] if set(args.platform) != {"atmega328p"} else []
    missing = [t for t in tools if shutil.which(t) is None]
    if missing:
        sys.exit("missing tools: " + ", ".join(missing))

    tester = Tester(args)
    seeds = range(args.first, args.first + args.count)
    checks, unusable, failures = 0, 0, []
    coverage = {}
    with ThreadPoolExecutor(args.jobs) as pool:
        for seed, (n, bad, failed, rows) in zip(seeds, pool.map(tester.test, seeds)):
            for name, platform, usable in rows:
                cell = coverage.setdefault(name, {}).setdefault(platform,
                    {"checks": 0, "unusableReferences": 0, "failures": 0})
                if usable:
                    cell["checks"] += len(args.levels)
                else:
                    cell["unusableReferences"] += 1
            checks += n
            unusable += len(bad)
            for name in bad:
                print(f"seed {seed}: no usable reference for {name}", flush=True)
            for f in failed:
                coverage[f["generator"]][f["platform"]]["failures"] += 1
                print(f"FAIL seed {seed} {f['platform']} -O{f['level']}: {f['problem']}\n"
                      f"  {f['command']}\n  {f['detail'].strip()}\n  Replay: {f['replay']}", flush=True)
            failures += failed
    # Reduce at most one mismatch in seed order, independent of job scheduling.
    mismatch = next((f for f in failures if f["problem"] == "wrong output"), None)
    if mismatch and args.reduce_attempts:
        name = mismatch["generator"]
        directory = tester.output / f"{mismatch['seed']}-{name}"
        compiler = next(cc for kind, _, cc, _ in KINDS if kind == name)
        tester.minimize(directory, compiler, mismatch, (directory / "expected.out").read_bytes())
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(
        {"first": args.first, "count": args.count, "platforms": args.platform,
         "levels": args.levels, "checks": checks, "unusableReferences": unusable,
         "coverage": coverage, "failures": failures}, indent=2) + "\n")
    print(f"{args.count} seeds, {checks} checks, {len(failures)} failures, "
          f"{unusable} without a usable reference")
    for name, platforms in coverage.items():
        for platform, cell in platforms.items():
            if cell["unusableReferences"] * 2 > args.count:
                sys.exit(f"too many programs without a reference for {name}/{platform}")
    return 1 if failures or not checks else 0


if __name__ == "__main__":
    sys.exit(main())
