#!/usr/bin/env python3
"""Check the instruction budget of ACK's full EM interpreter (em_int -n).

    python3 scripts/test-em-int-budget.py --staging .obj/staging --output DIR

Builds small readable EM44 programs with the staged ACK driver and runs them
in the staged em_int:
  * invalid budgets are refused before the program runs;
  * a program that loops forever stops at the budget: SIGXCPU termination
    (never a normal exit status), one stderr diagnostic, an int.mess message,
    and output written before the limit preserved;
  * the external-EM fixture gives identical stdout/stderr/status without a
    budget, with -n0 and with a generous budget;
  * the minimal passing budget of a runtime-less straight-line program equals
    its instruction count from the em_int -d disassembly (an independent
    count), so -nN runs exactly N instructions;
  * the fixture's exact instruction count N is derived by bisection over real
    runs and the boundary is checked directly: N passes, N - 1 stops.
"""

import argparse
import json
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/external-em/program.e"
EXPECTED_STDOUT = (ROOT / "tests/external-em/program.stdout").read_bytes()
EXPECTED_EXIT = 42
LOOP = " mes 2,4,4\n exp $main\n pro $main,0\n1\n bra *1\n end 0\n"
# Writes 8 bytes to stdout, then loops forever.
WRITE_LOOP = (" mes 2,4,4\n exp $main\n exp $write\nmsg\n rom 'before\\012\\012'\n"
              " pro $main,0\n loc 8\n lae msg\n loc 1\n cal $write\n asp 12\n1\n bra *1\n end 0\n")
# Runtime-less: entry is $_m_a_i_n itself; PAD pairs of loc/asp, then exit(7).
PAD = 50
STRAIGHT = (" mes 2,4,4\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n" + " loc 51966\n asp 4\n" * PAD
            + " loc 7\n loc 1\n mon\n end 0\n")
# Five instructions enter the handler. RTT returns to LIN 37, then exit(7).
RESUME_TRAP = (" mes 2,4,4\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n"
               " lpi $handler\n sig\n asp 4\n loc 1\n trp\n lin 37\n loc 7\n loc 1\n mon\n end 0\n"
               " pro $handler,0\n rtt\n end 0\n")
TRAP_SAME_LINE = (" mes 2,4,4\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n"
                  " lpi $handler\n sig\n asp 4\n loc 1\n lin 37\n trp\n"
                  " loc 7\n loc 1\n mon\n end 0\n"
                  " pro $handler,0\n lin 37\n rtt\n end 0\n")
# With ESET (trap 2) ignored, out-of-range SET/INN bit numbers must be safe:
# they must not read or write beyond the set, and a negative bit number reads 0.
SET_BOUNDS = ("#\n mes 2, EM_WSIZE, EM_PSIZE\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n"
              " loc 4\n sim\n"
              " loc -1\n loc -1\n loc -1\n loc -1\n loc -1\n loc 0\n"
              " loc 8*EM_WSIZE + 8\n inn EM_WSIZE\n zeq *1\n bra *4\n"
              "1\n asp EM_WSIZE*5\n"
              " loc 7\n loe word\n set\n loc -40\n inn EM_WSIZE\n zeq *5\n bra *4\n"
              # -1 is not bit 7: neither when tested nor in a new set
              "5\n loc 7\n loe word\n set\n loc -1\n inn EM_WSIZE\n zeq *6\n bra *4\n"
              "6\n loc -1\n loe word\n set\n loc 0\n cmu EM_WSIZE\n zeq *2\n bra *4\n"
              "2\n loc -1\n loc -1\n loc -1\n loc -1\n loc -1\n"
              " loc 8*EM_WSIZE + 8\n loe word\n set\n asp EM_WSIZE\n"
              " loc -1\n cmu EM_WSIZE\n zeq *3\n bra *4\n"
              "3\n asp EM_WSIZE*4\n loc 0\n loc 1\n mon\n"
              "4\n loc 1\n loc 1\n mon\n"
              "word\n rom EM_WSIZE\n end 0\n")
LIMIT_STATUS = -signal.SIGXCPU


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    staging = args.staging.resolve()
    interpreter = staging / "lib/ack/em_int"
    ack = staging / "bin/ack"
    work = args.output.resolve()
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    env = dict(os.environ, ACKDIR=str(staging))
    report = {"schemaVersion": 1, "cases": []}
    failures = []

    def expect(name, ok, detail=""):
        report["cases"].append({"name": name, "pass": bool(ok), "detail": detail})
        if not ok:
            failures.append(name)
        print("PASS" if ok else "FAIL", name, detail)

    def build(name, source, runtime=True):
        if source is not None:
            (work / (name + ".e")).write_text(source)
        result = subprocess.run([str(ack), "-mem44", *(["-.c"] if runtime else []),
                                 name + ".e", "-o", name + ".out"],
                                cwd=work, env=env, capture_output=True, timeout=120)
        if result.returncode:
            sys.exit("cannot build %s: %s" % (name, result.stderr.decode(errors="replace")))
        return work / (name + ".out")

    def run(image, *options):
        # Each run gets its own directory so int.mess belongs to that run only.
        directory = work / ("run-%d" % len(report.setdefault("runs", [])))
        directory.mkdir()
        try:
            result = subprocess.run([str(interpreter), *options, str(image)], cwd=directory,
                                    capture_output=True, timeout=30)
        except subprocess.TimeoutExpired:
            result = subprocess.CompletedProcess([], "timeout", b"", b"")
        mess = directory / "int.mess"
        result.messages = mess.read_bytes() if mess.exists() else b""
        report["runs"].append({"options": list(options), "image": image.name,
                               "status": result.returncode,
                               "stderr": result.stderr.decode(errors="replace")[-500:]})
        return result

    def stop_pc(result, budget):
        if result.returncode != LIMIT_STATUS:
            return None
        match = re.search(rb"instruction limit of (\d+) exceeded \((\d+) executed, next EM PC (\d+)\)\n\Z",
                          result.stderr)
        if match and int(match[1]) == int(match[2]) == budget:
            return int(match[3])
        return None

    def limited(result, budget):
        return stop_pc(result, budget) is not None

    shutil.copyfile(FIXTURE, work / "program.e")
    program = build("program", None)
    loop = build("loop", LOOP)
    write_loop = build("write-loop", WRITE_LOOP)
    straight = build("straight", STRAIGHT, runtime=False)
    trap = build("resume-trap", RESUME_TRAP, runtime=False)
    set_bounds = build("set-bounds", SET_BOUNDS, runtime=False)
    bounds_result = run(set_bounds)
    expect("ignored ESET keeps out-of-range SET/INN in bounds",
           bounds_result.returncode == 0,
           "status %s stderr %r" % (bounds_result.returncode, bounds_result.stderr[-200:]))

    def minimal_budget(image, status, high):
        """Smallest budget under which the program ends normally with status."""
        low = 1
        if run(image, "-n%d" % high).returncode != status:
            return None
        while low < high:
            middle = (low + high) // 2
            result = run(image, "-n%d" % middle)
            if result.returncode == status:
                high = middle
            elif limited(result, middle):
                low = middle + 1
            else:
                return None
        return low

    for bad in ("-n", "-nabc", "-n-1", "-n+5", "-n 5", "-n12x", "-n0x10",
                "-n18446744073709551616", "-n" + "9" * 40):
        result = run(program, bad)
        expect("refuse " + repr(bad),
               result.returncode == 1 and not result.stdout
               and b"bad instruction limit" in result.stderr,
               "status %s" % result.returncode)

    result = run(loop, "-n100000")
    expect("endless loop stops at the budget", limited(result, 100000),
           "status %s stderr %r" % (result.returncode, result.stderr.split(b": ")[-1][-200:]))
    message = re.search(rb"instruction limit of 100000 exceeded; program stopped at next EM PC (\d+)\b",
                        result.messages)
    expect("budget message in int.mess",
           message and int(message[1]) == stop_pc(result, 100000))
    expect("no core file", not any(path.name.startswith("core")
                                   for path in work.rglob("core*")))
    result = run(write_loop, "-n5000")
    expect("output before the limit is kept",
           limited(result, 5000) and result.stdout == b"before\n\n",
           "status %s stdout %r" % (result.returncode, result.stdout))

    baseline = run(program)
    expect("baseline", baseline.returncode == EXPECTED_EXIT and baseline.stdout == EXPECTED_STDOUT,
           "status %s" % baseline.returncode)
    for options in (("-n0",), ("-n1000000000000",), ("-n18446744073709551615",)):
        result = run(program, *options)
        expect("unchanged with " + options[0],
               (result.returncode, result.stdout, result.stderr)
               == (baseline.returncode, baseline.stdout, baseline.stderr))

    listing = subprocess.run([str(interpreter), "-d", str(straight)], cwd=work,
                             capture_output=True, timeout=30).stdout.decode()
    # The linker may pad the text segment after the exit MON.
    before_exit, monitor, _ = listing.partition(" MON\n")
    assert monitor, "missing straight-line exit"
    listed = len(re.findall(r"^ [A-Z]{3}\b", before_exit + monitor, re.M))
    # The disassembler prints the byte PC before every tenth instruction.
    # Wide LOC operands ensure these offsets differ from instruction counts.
    offsets = [int(pc) for pc in re.findall(r"^([0-9]+)$", listing, re.M)]
    for budget in (10, 50, 100):
        result = run(straight, "-n%d" % budget)
        expected_pc = offsets[budget // 10]
        expect("next PC after %d instructions" % budget,
               expected_pc != budget and stop_pc(result, budget) == expected_pc,
               "expected %d, got %s" % (expected_pc, stop_pc(result, budget)))
    measured = minimal_budget(straight, 7, 10 ** 4)
    expect("straight-line budget equals disassembled count",
           listed == 2 * PAD + 3 and measured == listed, "listed %d measured %s" % (listed, measured))
    result = run(straight, "-n%d" % (listed - 1))
    expect("straight-line count - 1 stops", limited(result, listed - 1), "status %s" % result.returncode)

    before_trap, in_handler, after_return = [
        stop_pc(run(trap, "-n%d" % n), n) for n in (4, 5, 6)]
    expect("trap and return consume one instruction each",
           None not in (before_trap, in_handler, after_return)
           and before_trap < after_return < in_handler
           and limited(run(trap, "-n9"), 9) and run(trap, "-n10").returncode == 7,
           "next PCs %s, %s, %s" % (before_trap, in_handler, after_return))

    line_only = run(trap, "-B37")
    at_boundary = run(trap, "-n7", "-B37")
    marker = rb"line stop: event 1, instructions 7, line 37, frame \d+, next EM PC (\d+), file <unknown>\n\Z"
    expect("handled trap counts at a line stop with or without a budget",
           line_only.returncode == at_boundary.returncode == LIMIT_STATUS
           and re.search(marker, line_only.stderr) and line_only.stderr == at_boundary.stderr,
           "line only %r, budget 7 %r" % (line_only.stderr, at_boundary.stderr))
    expect("budget 6 stops before the resumed LIN",
           after_return is not None and stop_pc(run(trap, "-n6", "-B37"), 6) == after_return)
    missed = run(trap, "-B38")
    expect("missing the resumed line leaves the trap return and exit intact",
           missed.returncode == 7 and not missed.stderr and not missed.stdout)

    same_line_trap = build("trap-same-line", TRAP_SAME_LINE, runtime=False)
    caller_line = run(same_line_trap, "-B37")
    handler_line = run(same_line_trap, "-E1", "-B37")
    caller = re.search(rb"event 1, instructions 5, line 37, frame (\d+),", caller_line.stderr)
    handler = re.search(rb"event 2, instructions 7, line 37, frame (\d+),", handler_line.stderr)
    expect("handler on the same line is a separate stop in a new frame",
           caller_line.returncode == handler_line.returncode == LIMIT_STATUS
           and caller and handler and caller[1] != handler[1],
           "caller %r, handler %r" % (caller_line.stderr, handler_line.stderr))

    # Minimal passing budget = exact instruction count of the program.
    count = minimal_budget(program, EXPECTED_EXIT, 10 ** 7)
    if count is None:
        sys.exit("cannot derive the fixture's instruction count")
    report["instructionCount"] = count
    exact = run(program, "-n%d" % count)
    expect("exact count %d passes" % count,
           (exact.returncode, exact.stdout, exact.stderr)
           == (baseline.returncode, baseline.stdout, baseline.stderr))
    above = run(program, "-n%d" % (count + 1))
    expect("count + 1 passes", above.returncode == EXPECTED_EXIT and above.stdout == EXPECTED_STDOUT)
    below = run(program, "-n%d" % (count - 1))
    expect("count - 1 stops at the limit", limited(below, count - 1),
           "status %s" % below.returncode)
    expect("count is plausible", 100 < count < 10 ** 6, str(count))

    report["status"] = "failed" if failures else "passed"
    (work / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    print("em_int budget: %d/%d passed" % (len(report["cases"]) - len(failures), len(report["cases"])))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
