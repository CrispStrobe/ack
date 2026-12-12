#!/usr/bin/env python3
"""Real narrow calls, results and handled traps on the staged interpreter.

Assembles three shapes of EM program for 2/2, 2/4 and 4/4 with the staged
``em_encode``/``em_ass`` and runs them through the staged ``em_int``:

* ``nested``  -- a caller local's address is relayed through two frames and
  dereferenced by a leaf; the word tag and the pointer result travel through
  ``CAL``, ``RET`` and ``LFR``.  A matching tag exits 42, a changed tag 0.
* ``rtt-ok``  -- ``SIG``/``TRP`` hand a trap to a guest handler that executes
  ``RTT``; the interrupted code then continues and exits with its own status.
  The trap frame's Function Return Area is empty, so this is the legal path.
* ``rtt-huge`` -- the same handler overwrites the trap frame's saved
  ``FRASize`` word with the largest value of its width before ``RTT``.  The
  restored result size cannot come from a legal frame, so the checked
  interpreter must refuse it with ``EMEMFLT`` (exit 1) instead of copying
  past the Function Return Area and the operand stack.

Every case runs in its own directory with a fixed ``argv[0]``; stdout must be
empty and stderr empty (or, for the refusal, exactly the trap diagnostic).

With ``--baseline`` the same images are replayed on a pre-change ``em_int``:
nested and rtt-ok must be identical, and the baseline must not produce the
clean refusal for rtt-huge.

Exit status: 0 pass, 1 failure, 77 required artifacts absent.

Usage:
  python3 tests/wide-model/rtt-result.py --staging .obj/w2/staging
  python3 tests/wide-model/rtt-result.py --staging .obj/w2/staging \
      --baseline .obj/fra-transfer/base/em_int
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]

NESTED = """ mes 2,{w},{p}
 exp $_m_a_i_n
 pro $_m_a_i_n,{w}
 loc {value}
 stl -{w}
 lal -{w}
 loc 7
 cal $relay
 asp {args}
 lfr {w}
 ret {w}
 end {w}
 pro $relay,0
 lal {w}
 loi {p}
 lol 0
 cal $leaf
 asp {args}
 lfr {w}
 ret {w}
 end 0
 pro $leaf,0
 lol 0
 loc 7
 bne *1
 lil {w}
 ret {w}
1
 loc 0
 ret {w}
 end 0
"""

RTT = """ mes 2,{w},{p}
 exp $_m_a_i_n
 pro $_m_a_i_n,{w}
 lpi $hnd
 sig
 asp {p}
 loc 5
 trp
 loc {status}
 ret {w}
 end {w}
 pro $hnd,0
{overwrite} rtt
 ret {w}
 end 0
"""


def cases(word, pointer):
    """(name, source, expected status, expected stderr substring or None)."""
    args = word + pointer
    nested = []
    for tag, status in ((7, 42), (8, 0)):
        source = NESTED.format(w=word, p=pointer, args=args, value=42 << (8 * (word - 1)))
        source = source.replace(" loc 7\n", " loc %d\n" % tag, 1)
        nested.append(("nested-%d%d-tag%d" % (word, pointer, tag), source, status, None))
    rtt_ok = ("rtt-ok-%d%d" % (word, pointer),
              RTT.format(w=word, p=pointer, status=33 << (8 * (word - 1)), overwrite=""),
              33, None)
    huge = (1 << (8 * word)) - 1
    rtt_huge = ("rtt-huge-%d%d" % (word, pointer),
                RTT.format(w=word, p=pointer, status=33 << (8 * (word - 1)),
                           overwrite=" loc %d\n stl %d\n" % (huge, 2 * word)),
                1, 'trap "Addressing non existent memory"')
    return nested + [rtt_ok, rtt_huge]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", default=".obj/w2/staging", type=Path)
    parser.add_argument("--baseline", type=Path,
                        help="pre-change em_int to compare the same images against")
    parser.add_argument("--interpreter", type=Path,
                        help="em_int to test instead of the staged one (e.g. a sanitized build)")
    parser.add_argument("--workdir", default=".obj/fra-transfer/runtime", type=Path)
    parser.add_argument("--output", help="write a JSON report here")
    args = parser.parse_args()

    staging = (ROOT / args.staging).resolve() if not args.staging.is_absolute() else args.staging
    tools = {name: staging / "lib/ack" / name for name in ("em_encode", "em_ass", "em_int")}
    if args.interpreter:
        tools["em_int"] = args.interpreter if args.interpreter.is_absolute() else (ROOT / args.interpreter)
    missing = [str(path) for path in tools.values() if not path.exists()]
    if missing:
        print("SKIP missing staged tools: " + ", ".join(missing))
        return 77
    work = (ROOT / args.workdir).resolve() if not args.workdir.is_absolute() else args.workdir
    work.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")

    report = {"checks": {}, "cases": {}}
    ok = True

    def record(name, passed, detail):
        nonlocal ok
        report["checks"][name] = {"passed": bool(passed), "detail": detail}
        print(("PASS " if passed else "FAIL ") + name + ": " + detail)
        ok = ok and bool(passed)

    def assemble(name, source):
        directory = work / name
        directory.mkdir(exist_ok=True)
        em = directory / (name + ".em")
        em.write_text(source)
        for command in ([tools["em_encode"], em, directory / (name + ".k")],
                        [tools["em_ass"], "-o", directory / (name + ".out"), directory / (name + ".k")]):
            result = subprocess.run([str(part) for part in command], cwd=directory,
                                    capture_output=True, text=True)
            if result.returncode != 0:
                return None, (result.stdout + result.stderr).strip()[-2000:]
        return directory / (name + ".out"), None

    def run(binary, image, directory):
        # Fixed argv[0] so baseline and candidate diagnostics are comparable.
        return subprocess.run(["em_int", str(image)], executable=str(binary),
                              cwd=directory, capture_output=True, text=True,
                              env=env, timeout=120)

    for word, pointer in ((2, 2), (2, 4), (4, 4)):
        for name, source, status, diagnostic in cases(word, pointer):
            image, error = assemble(name, source)
            if image is None:
                record("assemble/" + name, False, error)
                continue
            directory = image.parent
            result = run(tools["em_int"], image.name, directory)
            stderr = result.stderr
            if diagnostic is None:
                passed = (result.returncode == status and result.stdout == ""
                          and stderr == "")
                detail = "exit %d (want %d), stderr %r" % (result.returncode, status, stderr[:120])
            else:
                second = run(tools["em_int"], image.name, directory)
                passed = (result.returncode == 1 and diagnostic in stderr
                          and "Sanitizer" not in stderr
                          and (second.returncode, second.stderr) == (result.returncode, stderr))
                detail = "exit %d, %r" % (result.returncode, stderr.strip()[-160:])
            report["cases"][name] = {"status": result.returncode, "stdout": result.stdout,
                                     "stderr": stderr}
            record(name, passed, detail)

            if args.baseline:
                base = (ROOT / args.baseline).resolve() if not args.baseline.is_absolute() else args.baseline
                before = run(base, image.name, directory)
                if diagnostic is None:
                    same = ((before.returncode, before.stdout, before.stderr)
                            == (result.returncode, result.stdout, result.stderr))
                    record("baseline/" + name, same,
                           "exit %d/%d, %d/%d bytes stdout" % (
                               before.returncode, result.returncode,
                               len(before.stdout), len(result.stdout)))
                else:
                    # The pre-change copy ran far past the area; the point is
                    # that it did not refuse cleanly.
                    different = (before.returncode != 1 or diagnostic not in before.stderr)
                    record("baseline/" + name, different,
                           "exit %d (want not a clean refusal): %r" % (
                               before.returncode, before.stderr.strip()[-160:]))

    if args.output:
        with open(ROOT / args.output, "w") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")
    print("%d/%d runtime cases passed" % (
        sum(1 for c in report["checks"].values() if c["passed"]), len(report["checks"])))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
