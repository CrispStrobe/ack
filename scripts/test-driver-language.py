#!/usr/bin/env python3
"""Check that the ACK driver's -x option applies in command-line order."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    staging = parser.parse_args().staging.resolve()
    driver = [staging / "bin/ack", "-mem44"]
    env = dict(os.environ, ACKDIR=str(staging))
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        (work / "helper").write_text("int answer(void) { return 42; }\n")
        (work / "main.c").write_text(
            "#include <stdio.h>\n"
            "int answer(void);\n"
            "int main(void) { printf(\"%d\\n\", answer()); return 0; }\n"
        )
        (work / "program").write_text("program probe(output); begin writeln(42) end.\n")

        # A reset before main.c must leave the preceding extensionless C input forced.
        subprocess.run([*driver, "-x", "c", "helper", "-x", "none", "main.c", "-o", "main.out"],
                       cwd=work, env=env, check=True, timeout=30)
        run = subprocess.run([staging / "lib/ack/em_int", "main.out"], cwd=work,
                             capture_output=True, check=True, timeout=15)
        if run.stdout != b"42\n" or run.stderr:
            raise RuntimeError(f"Unexpected linked program output: {run!r}")

        # Each extensionless input needs its own frontend, in either order.
        for args in (("-xc", "helper", "-x", "pascal", "program"),
                     ("-xpascal", "program", "-x", "c", "helper")):
            subprocess.run([*driver, "-c.k", *args], cwd=work, env=env,
                           check=True, timeout=30)
            for artifact in ("helper.k", "program.k"):
                path = work / artifact
                if not path.stat().st_size:
                    raise RuntimeError(f"Compiler produced an empty {artifact}")
                path.unlink()
        # An attached "none" resets too: main.c keeps its own language.
        subprocess.run([*driver, "-xpascal", "program", "-xnone", "-c.k", "main.c"],
                       cwd=work, env=env, check=True, timeout=30)
        for artifact in ("program.k", "main.k"):
            (work / artifact).unlink()

        # -v names an input that has no suffix as it is.
        verbose = subprocess.run([*driver, "-v", "-c.k", "-xc", "helper"], cwd=work, env=env,
                                 capture_output=True, check=True, timeout=30)
        if b"(null)" in verbose.stdout + verbose.stderr:
            raise RuntimeError(f"-v printed a missing suffix: {verbose!r}")
        (work / "helper.k").unlink()

        # A forced occam source finds dec.ocm in occam's include directory.
        (work / "channels").write_bytes(
            (Path(__file__).resolve().parents[1] / "tests/occam/channels.ocm").read_bytes())
        subprocess.run([*driver, "-c.k", "-x", "occam", "channels"], cwd=work, env=env,
                       check=True, timeout=30)
        original = (work / "helper").read_bytes()
        refused = subprocess.run([*driver, "-xc", "helper", "-x", "none", "main.c", "-o", "helper"],
                                 cwd=work, env=env, capture_output=True, timeout=30)
        diagnostics = refused.stdout + refused.stderr
        if (refused.returncode == 0 or b"attempt to overwrite helper" not in diagnostics
                or (work / "helper").read_bytes() != original):
            raise RuntimeError(f"Driver failed to protect an input pathname: {refused!r}")
    print("EM44 driver language selection passed for -x none, both mixed input orders, -v and occam")


if __name__ == "__main__":
    main()
