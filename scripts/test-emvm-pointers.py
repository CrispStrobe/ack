#!/usr/bin/env python3
"""Check compact pointer differences against EM22 and explicit integer results."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def program():
    # All addresses are in one object. Mask integer overflow for SBS 2 so
    # the full interpreter also returns the low word outside the signed range.
    lines = [" mes 2,2,2", " exp $main", "base", " bss 32770,0,0",
             " pro $main,0", " mes 3", " mes 9,0", " loc 8", " sim"]
    failures = {}
    for width in (4, 2):
        for delta in (0, 32767, 32768, 32769, -32767, -32768, -32769):
            code = 11 + len(failures)
            failures[code] = f"SBS {width}, difference {delta}"
            expected = (f"ldc {delta}" if width == 4 else
                        f"loc {(delta + 32768) % 65536 - 32768}")
            lines.extend([f" lae base+{max(delta, 0)}", f" lae base+{max(-delta, 0)}",
                          f" sbs {width}", f" {expected}", f" cmu {width}",
                          f" zeq *{code}", f" loc {code}", " ret 2", str(code)])
    lines.extend([" loc 42", " ret 2", " end 0"])
    return "\n".join(lines) + "\n", failures


def check(stage, mini, host, work):
    env = dict(os.environ, ACKDIR=str(stage), UBSAN_OPTIONS="halt_on_error=1")
    source, failures = program()
    (work / "diff.e").write_text(source, encoding="ascii")
    for level in range(5):
        image = work / f"diff-{level}.out"
        subprocess.run([stage / "bin/ack", "-memvm", "-.c", f"-O{level}",
                        "diff.e", "-o", image], cwd=work, env=env, check=True, timeout=30)
        for runner in (stage / "lib/ack/em_int", mini, host):
            result = subprocess.run([runner, image], cwd=work, env=env,
                                    capture_output=True, timeout=15)
            if (result.returncode, result.stdout, result.stderr) != (42, b"", b""):
                reason = failures.get(result.returncode, "unexpected result")
                raise ValueError(f"{runner} -O{level} {reason}: {result}")
    print(f"EMVM pointers: {len(failures)} checks per image, 5 builds, 15 executions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--mini", required=True, type=Path)
    parser.add_argument("--host", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(args.staging.resolve(), args.mini.resolve(), args.host.resolve(), Path(tmp))
