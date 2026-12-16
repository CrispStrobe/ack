#!/usr/bin/env python3
"""Check the source line stops of ACK's full EM interpreter (em_int -E/-B/-S).

    python3 scripts/test-em-int-lines.py --staging .obj/staging --output DIR

A line event is one executed LIN or LNI instruction (an immediate repeat for the
same line and file counts once). em_int stops at the first
event after -E<k> events that is a -B<line> breakpoint or satisfies the step
(-Si into, -So<LB> over, -Su<LB> out); it then ends like an exhausted -n budget
(SIGXCPU natively) after one machine-readable stderr line. Builds small C and
Pascal programs with line information (ack -NL) and checks:
  * stepping into from every event reproduces the line trace of the run, and
    replay is deterministic: -E<k> -Si stops at event k + 1;
  * a breakpoint in a called procedure stops in a deeper frame (smaller LB);
  * a file-qualified breakpoint distinguishes equal lines in two translation units;
  * step over a call stays in the caller's frame, step into enters the callee,
    step out of the callee returns to the caller's frame;
  * a breakpoint on a line that never runs, and a program without line
    information, run to their normal exit with unchanged output;
  * output written before a stop is preserved;
  * an opt-in frame local read preserves exact initialized and undefined bytes;
  * malformed options are refused before the program runs.
"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys

C_PROGRAM = """#include <stdio.h>

int square(int n)
{
\tint r = n * n;
\treturn r;
}

int main(void)
{
\tint i, total = 0;
\tfor (i = 1; i <= 3; i++) {
\t\ttotal += square(i);
\t}
\tprintf("%d\\n", total);
\treturn 0;
}
"""
# Lines of main and square that execute, in order.
C_TRACE = [11, 12, 12] + [13, 5, 6, 12, 12] * 3 + [15, 16]
TWICE_PROGRAM = "int square(int n)\n{\n\treturn n * n;\n}\n\nint main(void)\n{\n\treturn square(3) - 9;\n}\n"
PASCAL_PROGRAM = "program p(output);\nvar i: integer;\nbegin\n  for i := 1 to 2 do\n    writeln(i)\nend.\n"
STOP = re.compile(r"line stop: event (\d+), instructions (\d+), line (\d+), frame (\d+), "
                  r"next EM PC (\d+), file (.*)")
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
    report = {"schemaVersion": 1, "cases": [], "runs": []}
    failures = []

    def expect(name, ok, detail=""):
        report["cases"].append({"name": name, "pass": bool(ok), "detail": detail})
        if not ok:
            failures.append(name)
        print("PASS" if ok else "FAIL", name, detail)

    def build(name, source, *flags):
        (work / name).write_text(source)
        image = work / (name.split(".")[0] + ("-lines" if "-NL" in flags else "") + ".out")
        result = subprocess.run([str(ack), "-mem44", *flags, name, "-o", image.name],
                                cwd=work, env=env, capture_output=True, timeout=120)
        if result.returncode:
            sys.exit("cannot build %s: %s" % (name, result.stderr.decode(errors="replace")))
        return image

    def run(image, *options):
        directory = work / ("run-%d" % len(report["runs"]))
        directory.mkdir()
        result = subprocess.run([str(interpreter), *options, str(image)], cwd=directory,
                                capture_output=True, timeout=30)
        mess = directory / "int.mess"
        result.messages = mess.read_bytes() if mess.exists() else b""
        stops = STOP.findall(result.stderr.decode(errors="replace"))
        result.stop = None
        if len(stops) == 1:
            events, executed, line, frame, pc, file = stops[0]
            result.stop = {"events": int(events), "instructions": int(executed), "line": int(line),
                           "frame": int(frame), "nextPC": int(pc), "file": file}
        result.stops = len(stops)
        report["runs"].append({"options": list(options), "image": image.name,
                               "status": result.returncode, "stop": result.stop})
        return result

    def stopped(result):
        return result.returncode == LIMIT_STATUS and result.stops == 1 and result.stop is not None

    program = build("prog.c", C_PROGRAM, "-NL")
    plain = run(program)
    expect("C program runs to its exit", plain.returncode == 0 and plain.stdout == b"14\n",
           repr(plain.stdout))

    # Step into from every event: the trace is the run's line sequence.
    trace, frames, counts = [], [], []
    for skip in range(len(C_TRACE) + 1):
        result = run(program, "-E%d" % skip, "-Si")
        if result.returncode == 0:
            expect("stepping ends at the program exit", skip == len(C_TRACE)
                   and result.stdout == b"14\n", "after %d events" % skip)
            break
        if not stopped(result) or result.stop["events"] != skip + 1:
            expect("-E%d -Si stops at event %d" % (skip, skip + 1), False, result.stderr[-300:])
            break
        trace.append(result.stop["line"])
        frames.append(result.stop["frame"])
        counts.append(result.stop["instructions"])
    expect("the step trace matches the executed lines", trace == C_TRACE, str(trace))
    expect("the instruction count rises at each event", counts == sorted(set(counts)), str(counts))
    expect("every stop names the source file", all(run_["stop"] is None or run_["stop"]["file"] == "prog.c"
                                                   for run_ in report["runs"]))
    main_frame = frames[0] if frames else None
    square_frames = {frame for line, frame in zip(trace, frames) if line in (5, 6)}
    expect("the callee runs in one deeper frame", len(square_frames) == 1
           and main_frame is not None and min(square_frames) < main_frame, str(sorted(set(frames))))

    hit = run(program, "-B5")
    expect("a breakpoint in the callee stops there", stopped(hit) and hit.stop["line"] == 5
           and hit.stop["events"] == 5 and hit.stop["frame"] < main_frame, str(hit.stop))
    again = run(program, "-E5", "-B5")
    expect("continuing from a breakpoint replays to its next hit",
           stopped(again) and again.stop["events"] == 10 and again.stop["line"] == 5, str(again.stop))
    message = b"line stop" in hit.messages
    expect("int.mess records the stop", message, hit.messages[-200:].decode(errors="replace"))

    over = run(program, "-E4", "-So%d" % main_frame)
    expect("step over the call stays in main", stopped(over) and over.stop["line"] == 12
           and over.stop["frame"] == main_frame and over.stop["events"] == 7, str(over.stop))
    into = run(program, "-E4", "-Si")
    expect("step into enters the callee", stopped(into) and into.stop["line"] == 5, str(into.stop))
    if into.stop:
        out = run(program, "-E5", "-Su%d" % into.stop["frame"])
        expect("step out returns to main", stopped(out) and out.stop["frame"] == main_frame
               and out.stop["line"] == 12, str(out.stop))
        next_line = run(program, "-E5", "-So%d" % into.stop["frame"])
        expect("step over inside the callee goes to its next line", stopped(next_line)
               and next_line.stop["line"] == 6, str(next_line.stop))

    never = run(program, "-B14")
    expect("a breakpoint that never runs leaves the run unchanged",
           never.returncode == 0 and never.stdout == b"14\n" and never.stops == 0, repr(never.stderr[-200:]))
    without = build("prog.c", C_PROGRAM)
    unmarked = run(without, "-Si")
    expect("a program without line information never stops",
           unmarked.returncode == 0 and unmarked.stdout == b"14\n" and unmarked.stops == 0)

    # Both return statements are on line 4. The caller reaches it first.
    (work / "callee.c").write_text("int callee(void)\n\n{\n    return 42;\n}\n")
    pair = build("caller.c", "extern int callee(void);\nint main(void)\n{\n    return callee();\n}\n",
                 "-NL", "callee.c")
    numeric = run(pair, "-B4")
    caller = run(pair, "-B4:caller.c")
    callee = run(pair, "-B4:callee.c")
    expect("unqualified breakpoint hits the caller first", stopped(numeric)
           and numeric.stop["file"] == "caller.c" and numeric.stop["line"] == 4, str(numeric.stop))
    expect("file-qualified caller matches the numeric stop", stopped(caller) and caller.stop == numeric.stop)
    expect("same line in the callee has its own stop", stopped(callee) and stopped(caller)
           and callee.stop["file"] == "callee.c" and callee.stop["line"] == 4
           and callee.stop["frame"] < caller.stop["frame"], str(callee.stop))
    if stopped(caller):
        replay = run(pair, "-E%d" % caller.stop["events"], "-B4:callee.c")
        expect("continuing to the qualified callee replays the same stop",
               stopped(replay) and replay.stop == callee.stop, str(replay.stop))
    mixed = run(pair, "-B4:callee.c", "-B4")
    expect("numeric and file-qualified breakpoints stop at the earliest match",
           stopped(mixed) and mixed.stop == caller.stop)
    miss = run(pair, "-B4:Callee.c")
    expect("a different filename leaves the exit unchanged",
           miss.returncode == 42 and miss.stops == 0 and not miss.stdout, str(miss.stop))

    # Unoptimized cemcom emits each statement's LIN twice in a row (the -O0
    # .e has "lin 8 / lin 8"); with no code in between that is one line event.
    for level in ("-O0", "-O1"):
        twice = build("twice%s.c" % level, TWICE_PROGRAM, "-NL", level)
        twice_trace = []
        for skip in range(4):
            result = run(twice, "-E%d" % skip, "-Si")
            if not stopped(result):
                break
            twice_trace.append(result.stop["line"])
        expect("a repeated LIN is one event at %s" % level, twice_trace == [8, 3], str(twice_trace))

    pascal = build("p.p", PASCAL_PROGRAM, "-NL")
    first = run(pascal, "-Si")
    expect("Pascal stops at its first statement line", stopped(first) and first.stop["line"] == 4
           and first.stop["file"] == "p.p", str(first.stop))
    qualified = run(pascal, "-B4:p.p")
    expect("Pascal accepts a breakpoint qualified by its emitted filename",
           stopped(qualified) and qualified.stop == first.stop, str(qualified.stop))
    second = run(pascal, "-E2", "-B5")
    expect("output written before a stop is preserved", stopped(second) and second.stop["line"] == 5
           and second.stdout.split() == [b"1"], repr(second.stdout))

    local_source = Path(__file__).resolve().parents[1] / "tests/external-em/frame-locals.e"
    local_image = build(local_source.name, local_source.read_text(), "-.c")
    for line, distance, length, expected in (
            (7, 12, 12, "?" * 24),
            (8, 12, 12, "????????efcdab8967452301"),
            (8, 13, 4, "unavailable")):
        inspected = run(local_image, "-B%d" % line, "-V%d:%d" % (distance, length))
        suffix = "frame locals: offset -%d, length %d, hex %s\n" % (distance, length, expected)
        expect("frame local read at line %d, offset -%d" % (line, distance), stopped(inspected)
               and inspected.stderr.endswith(suffix.encode()), repr(inspected.stderr))
    no_stop = run(local_image, "-B99", "-V4:4")
    expect("frame local reads require a reached stop", no_stop.returncode == 0 and not no_stop.stderr)

    for option in ("-Sx", "-Si1", "-So", "-Su", "-So-1", "-B0", "-B", "-Bx", "-B4:", "-B0:file",
                   "-B4:bad\tfile", "-B4:" + "a" * 241, "-E", "-E-1", "-V4:4", "-V2:3"):
        refused = run(program, option)
        expect("%s is refused" % option, refused.returncode == 1 and not refused.stdout
               and b"bad option" in refused.stderr, repr(refused.stderr[-200:]))
    many = run(program, *["-B%d" % (line + 1) for line in range(65)])
    expect("more than 64 breakpoints are refused", many.returncode == 1 and b"bad option" in many.stderr)

    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    if failures:
        sys.exit("%d line-stop checks failed: %s" % (len(failures), ", ".join(failures)))
    print("all %d line-stop checks passed" % len(report["cases"]))


if __name__ == "__main__":
    main()
