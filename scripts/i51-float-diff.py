#!/usr/bin/env python3
"""Randomized differential test of the i51 floating point (I51-PLAN M3.10).

A generated C program draws operand pairs from a xorshift32 generator and
writes, for each pair, the bits of a + b, a - b, a * b, a / b, the result
of the comparisons, (long)a, (float)(long)bits and (float)(unsigned
long)bits to the UART. The same generator runs here, and every result is
compared bit for bit with IEEE-754 binary32 arithmetic computed exactly
(fractions), rounded to nearest, ties to even -- with the documented
i51 deviations: denormal operands count as zero and denormal results
become zero; any NaN matches any NaN.

    i51-float-diff.py --staging <ack prefix> --emu8051-run <runner>
                      [--plat stc12 --part 0] [--count 300] [--seed 1]
                      [--optimize 0|1] [--output <fresh directory>]
                      [--sdcc sdcc]     also run SDCC's build of the program
"""
import argparse
from contextlib import nullcontext
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

from brickwright_provenance import staged_inventory

SPECIAL = [0x00000000, 0x80000000, 0x7F800000, 0xFF800000, 0x3F800000, 0xBF800000,
           0x7F7FFFFF, 0xFF7FFFFF, 0x00800000, 0x80800000, 0x7FC00000, 0x4B800000,
           0x4B7FFFFF, 0x34000000, 0x33800000, 0x3F000000]

PROGRAM = r"""
#include "test.h"

typedef union { float f; uint32_t u; } fu;
static uint32_t s;
static const uint32_t special[16] = { %(special)s };

static uint32_t rnd(void)
{
	s ^= s << 13;
	s ^= s >> 17;
	s ^= s << 5;
	return s;
}

static uint32_t gen(void)
{
	uint32_t r = rnd();
	uint32_t k = rnd();
	uint32_t e;
	switch ((unsigned)(k >> 8) & 7)
	{
		case 0:
			return special[(unsigned)(k >> 16) & 15];
		case 1:
		case 2:
			e = 1 + (k >> 20) %% 254;
			break;
		case 3:
			e = 0; /* random positive and negative subnormal operands */
			break;
		default:
			e = 120 + ((k >> 20) & 15);
			break;
	}
	return (r & 0x807FFFFFUL) | (e << 23);
}

static void out(uint32_t u)
{
	write(1, &u, 4);
}

int main(void)
{
	fu a, b, r;
	unsigned i;
	unsigned char c;

	s = %(seed)dUL;
	for (i = 0; i < %(count)d; i++)
	{
		a.u = gen();
		b.u = gen();
		r.f = a.f + b.f; out(r.u);
		r.f = a.f - b.f; out(r.u);
		r.f = a.f * b.f; out(r.u);
		r.f = a.f / b.f; out(r.u);
		c = (a.f < b.f) | (a.f <= b.f) << 1 | (a.f == b.f) << 2
		    | (a.f != b.f) << 3 | (a.f > b.f) << 4 | (a.f >= b.f) << 5;
		write(1, &c, 1);
		if (a.f > -2147483648.0f && a.f < 2147483648.0f)
			out((uint32_t)(long)a.f);
		else
			out(0);
		r.f = (float)(long)b.u; out(r.u);
		r.f = (float)b.u; out(r.u);
	}
	finished();
	return 0;
}
"""

RECORD = 4 * 4 + 1 + 3 * 4
MASK = 0xFFFFFFFF


class Gen:
    def __init__(self, seed):
        self.s = seed & MASK

    def rnd(self):
        s = self.s
        s ^= (s << 13) & MASK
        s ^= s >> 17
        s ^= (s << 5) & MASK
        self.s = s
        return s

    def gen(self):
        r = self.rnd()
        k = self.rnd()
        sel = (k >> 8) & 7
        if sel == 0:
            return SPECIAL[(k >> 16) & 15]
        e = (0 if sel == 3 else 1 + (k >> 20) % 254
             if sel in (1, 2) else 120 + ((k >> 20) & 15))
        return (r & 0x807FFFFF) | (e << 23)


def is_nan(u):
    return (u & 0x7F800000) == 0x7F800000 and (u & 0x7FFFFF) != 0


def decode(u):
    """binary32 bits -> Fraction, or 'inf'/'-inf'/'nan'; denormals -> 0."""
    sign = -1 if u >> 31 else 1
    e = (u >> 23) & 0xFF
    m = u & 0x7FFFFF
    if e == 0xFF:
        return "nan" if m else ("inf" if sign > 0 else "-inf")
    if e == 0:
        return ("zero", sign)
    return sign * Fraction(m | 0x800000) * Fraction(2) ** (e - 150)


def round32(x, sign_if_zero=1):
    """Fraction -> binary32 bits, nearest-even, overflow to inf; results
    below the smallest normal number become zero (no denormals)."""
    if x == 0:
        return 0x80000000 if sign_if_zero < 0 else 0
    sign = 0x80000000 if x < 0 else 0
    x = abs(x)
    e = x.numerator.bit_length() - x.denominator.bit_length()
    if Fraction(2) ** e > x:
        e -= 1
    # x in [2^e, 2^(e+1)); significand with 23 fraction bits
    scaled = x / Fraction(2) ** (e - 23)
    q = scaled.numerator // scaled.denominator
    rem = scaled - q
    if rem > Fraction(1, 2) or (rem == Fraction(1, 2) and q & 1):
        q += 1
    if q == 1 << 24:
        q >>= 1
        e += 1
    be = e + 127
    if be >= 255:
        return sign | 0x7F800000
    if be <= 0:
        return sign
    return sign | (be << 23) | (q & 0x7FFFFF)


def ieee_op(op, a, b):
    """Expected bits of a op b (a, b: bits)."""
    if is_nan(a) or is_nan(b):
        return "nan"
    x, y = decode(a), decode(b)
    sx = -1 if a >> 31 else 1
    sy = -1 if b >> 31 else 1
    zx, zy = isinstance(x, tuple), isinstance(y, tuple)
    ix, iy = isinstance(x, str), isinstance(y, str)
    if op == "-":
        b ^= 0x80000000
        return ieee_op("+", a, b)
    if op == "+":
        if ix and iy:
            return a if sx == sy else "nan"
        if ix:
            return a
        if iy:
            return b
        if zx and zy:
            return 0x80000000 if sx < 0 and sy < 0 else 0
        if zx:
            return b if not zy else 0
        if zy:
            return a
        s = x + y
        return round32(s, 1)
    sign = sx * sy
    inf = 0x7F800000 | (0x80000000 if sign < 0 else 0)
    zero = 0x80000000 if sign < 0 else 0
    if op == "*":
        if (ix and zy) or (iy and zx):
            return "nan"
        if ix or iy:
            return inf
        if zx or zy:
            return zero
        return round32(x * y, sign)
    if op == "/":
        if (ix and iy) or (zx and zy):
            return "nan"
        if ix or zy:
            return inf
        if iy or zx:
            return zero
        return round32(x / y, sign)
    raise ValueError(op)


def value(u):
    """Comparable value: Fraction, +-inf as large numbers, zeros equal."""
    d = decode(u)
    if isinstance(d, tuple):
        return Fraction(0)
    if d == "inf":
        return Fraction(2) ** 200
    if d == "-inf":
        return -Fraction(2) ** 200
    return d


def compare_bits(a, b):
    if is_nan(a) or is_nan(b):
        # i51: a NaN compares as "greater" (documented); SDCC: varies
        return None
    x, y = value(a), value(b)
    return (x < y) | (x <= y) << 1 | (x == y) << 2 | (x != y) << 3 | (x > y) << 4 | (x >= y) << 5


def cfi(a):
    if is_nan(a):
        return None
    d = decode(a)
    if isinstance(d, (tuple, str)):
        return 0 if isinstance(d, tuple) else None
    if not (-2 ** 31 < d < 2 ** 31):
        return 0
    t = int(d)  # truncates toward zero
    return t & MASK


def cif(b, signed):
    v = b - (1 << 32) if signed and b >> 31 else b
    return round32(Fraction(v), 1)


def check(out, count, seed, who):
    g = Gen(seed)
    bad = []
    n = 0
    for i in range(count):
        a, b = g.gen(), g.gen()
        rec = out[i * RECORD:(i + 1) * RECORD]
        if len(rec) < RECORD:
            bad.append(f"{who}: output ends at record {i}")
            break
        got = struct.unpack("<4IB3I", rec)
        for k, op in enumerate("+-*/"):
            exp = ieee_op(op, a, b)
            n += 1
            r = got[k]
            if exp == "nan":
                ok = is_nan(r)
            else:
                ok = r == exp
                # the smallest normal number: rounding there may differ
                # from a flushing host; accept zero of the same sign.
                if not ok and (exp & 0x7FFFFFFF) == 0x00800000 and r == (exp & 0x80000000):
                    ok = True
            if not ok:
                bad.append(f"{who}: {a:08x} {op} {b:08x} = {r:08x}, expected "
                           f"{exp if exp == 'nan' else format(exp, '08x')}")
        exp = compare_bits(a, b)
        n += 1
        if exp is not None and got[4] != exp:
            bad.append(f"{who}: compare {a:08x} {b:08x} = {got[4]:#04x}, expected {exp:#04x}")
        exp = cfi(a)
        n += 1
        if exp is not None and got[5] != exp:
            bad.append(f"{who}: (long){a:08x} = {got[5]:08x}, expected {exp:08x}")
        for k, signed in ((6, True), (7, False)):
            exp = cif(b, signed)
            n += 1
            if got[k] != exp:
                bad.append(f"{who}: ({'long' if signed else 'unsigned long'}){b:08x} -> float "
                           f"= {got[k]:08x}, expected {exp:08x}")
    return n, bad


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--part", default="0")
    p.add_argument("--count", type=int, default=300)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--cycles", type=int, default=2_000_000_000)
    p.add_argument("--optimize", type=int, choices=(0, 1), default=1)
    p.add_argument("--output", type=Path,
                   help="retain generated source, images, UART bytes, diagnostics and source-bound qualification.json")
    p.add_argument("--sdcc", help="also build with SDCC -mmcs51 and check that")
    args = p.parse_args()
    if not 1 <= args.count <= 65535:
        p.error("--count must be from 1 to 65535 (the target loop uses a 16-bit unsigned counter)")
    if args.cycles < 1:
        p.error("--cycles must be positive")
    staging = args.staging.resolve()
    runner = args.emu8051_run.resolve()
    if args.output:
        args.output = args.output.resolve()
        if args.output.exists():
            p.error("use a fresh --output directory")
        if args.output.is_relative_to(staging):
            p.error("--output must be outside the compiler installation")
        args.output.mkdir(parents=True)
    env = dict(os.environ, ACKDIR=str(staging))
    lib = root / "tests/plat/lib"
    seed = (args.seed & MASK) or 1
    src = PROGRAM % {"special": ", ".join(f"0x{u:08X}UL" for u in SPECIAL),
                     "seed": seed, "count": args.count}
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    inputs = [Path(__file__).resolve(), lib / "test.c", lib / "test.h",
              root / "mach/i51/be/be.c", root / "mach/i51/be/ra.h",
              root / "mach/i51/libem/float.s", root / "lang/cem/libcc.ansi/headers/float.h",
              root / "plat" / args.plat / "descr", root / "plat" / args.plat / "include/ack/plat.h"]
    if args.sdcc:
        inputs += [root / "scripts/i51-sweep" / name for name in ("shim.c", "test.h", "unistd.h")]
    inventory = staged_inventory(staging)
    identities = {str(path.relative_to(root)): sha(path) for path in inputs}
    report = {"schemaVersion": 1, "status": "running",
              "scope": "Native ACK binary32 arithmetic and documented deviations against an exact Fraction oracle; no hosted compiler or general float conformance claim",
              "sourceRevision": subprocess.check_output(
                  ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
              "sourceSha256": identities, "staging": inventory,
              "runnerSha256": sha(runner), "target": args.plat, "part": args.part,
              "optimization": args.optimize, "operandPairs": args.count,
              "seed": seed, "cycleBudget": args.cycles, "commands": []}
    failed = True
    temporary = nullcontext(args.output) if args.output else tempfile.TemporaryDirectory()
    with temporary as tmp:
        tmp = Path(tmp)
        (tmp / "fdiff.c").write_text(src)
        report["generatedSourceSha256"] = sha(tmp / "fdiff.c")

        def save():
            (tmp / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")

        def execute(label, command, timeout, command_env=None):
            row = {"label": label, "command": [str(arg) for arg in command]}
            report["commands"].append(row)
            save()
            try:
                result = subprocess.run(command, cwd=tmp, env=command_env,
                                        stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
                stdout, stderr = result.stdout, result.stderr
                row.update(exitCode=result.returncode, timedOut=False)
            except subprocess.TimeoutExpired as error:
                stdout, stderr = error.stdout or b"", error.stderr or b""
                row.update(exitCode=None, timedOut=True)
                raise
            finally:
                if "stdout" in locals():
                    for stream, data in (("stdout", stdout), ("stderr", stderr)):
                        name = label + "." + stream + ".bin"
                        (tmp / name).write_bytes(data)
                        row[stream] = {"file": name, "bytes": len(data),
                                       "sha256": hashlib.sha256(data).hexdigest()}
                save()
            return result

        save()
        try:
            compiled = execute("ack.compile", [str(staging / "bin/ack"), f"-m{args.plat}",
                f"-O{args.optimize}", "-o", "fdiff.ihx", "fdiff.c", str(lib / "test.c"), f"-I{lib}"],
                60, env)
            if compiled.returncode:
                raise RuntimeError("ACK compilation failed; see retained compiler diagnostics")
            report["artifact"] = {"file": "fdiff.ihx", "sha256": sha(tmp / "fdiff.ihx")}
            execution = execute("ack.run", [str(runner), "-p", args.part, "-n", str(args.cycles),
                                             str(tmp / "fdiff.ihx")], 1800)
            out = execution.stdout
            valid = (execution.returncode == 0 and not execution.stderr
                     and len(out) == args.count * RECORD + len(b"@@FINISHED\n\0")
                     and out.endswith(b"@@FINISHED\n\0"))
            if not valid:
                print("ACK: invalid execution status, diagnostics or final marker/status byte")
            n, bad = check(out, args.count, seed, "ACK")
            report["comparison"] = {"resultsCounted": n, "mismatches": bad,
                                    "validTermination": valid}
            for b in bad[:30]:
                print(b)
            print(f"ACK: {max(0, n - len(bad))}/{n} results as IEEE-754 binary32 "
                  f"({args.count} operand pairs, seed {seed})")
            failed = not valid or bool(bad)
            if args.sdcc:
                shim = root / "scripts/i51-sweep"
                flags = ["-mmcs51", "--model-large", "--std-c99", f"-I{shim}"]
                for index, cmd in enumerate((
                        [args.sdcc, *flags, "-c", "fdiff.c", "-o", "t.rel"],
                        [args.sdcc, *flags, "-DENTRY=sweep_main", "-c", str(shim / "shim.c"),
                         "-o", "shim.rel"],
                        [args.sdcc, *flags, "--xram-size", "1024", "--code-size", "61440",
                         "-o", "t.ihx", "shim.rel", "t.rel"])):
                    if "fdiff.c" in cmd:
                        cmd.insert(1, "-Dmain=sweep_main")
                    if execute("sdcc.compile" + str(index), cmd, 60).returncode:
                        raise RuntimeError("requested SDCC reference compilation failed")
                execution = execute("sdcc.run", [str(runner), "-p", args.part, "-n", str(args.cycles),
                                                  str(tmp / "t.ihx")], 1800)
                n, bad = check(execution.stdout, args.count, seed, "SDCC")
                report["sdccReference"] = {"resultsCounted": n, "mismatches": bad,
                                           "affectsACKQualification": False}
                for b in bad[:10]:
                    print(b)
                print(f"SDCC (reference only): {n - len(bad)}/{n} results as IEEE-754 binary32")
            report["status"] = "failed" if failed else "passed"
        except BaseException as error:
            report["status"] = "failed"
            report["error"] = repr(error)
            raise
        finally:
            report["sourceUnchanged"] = all(sha(root / path) == digest for path, digest in identities.items())
            report["stagingUnchanged"] = staged_inventory(staging) == inventory
            report["runnerUnchanged"] = sha(runner) == report["runnerSha256"]
            if not all(report[name] for name in ("sourceUnchanged", "stagingUnchanged", "runnerUnchanged")):
                report["status"] = "failed"
                failed = True
            save()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
