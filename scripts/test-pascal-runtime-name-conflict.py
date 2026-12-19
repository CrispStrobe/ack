#!/usr/bin/env python3
"""Check that Pascal procedures named malloc/free do not clash with libc."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


SOURCE = """\
program callmalloc(output);

var p : ^integer;

procedure malloc;
begin
   writeln('malloc ok');
end;

procedure free;
begin
   writeln('free ok');
end;

begin
   new(p);
   dispose(p);
   malloc;
   free;
end.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    staging = parser.parse_args().staging.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    ack = staging / "bin/ack"

    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        source = work / "callmalloc.p"
        source.write_text(SOURCE)
        binary = work / "callmalloc"
        compiled = subprocess.run(
            [ack, "-mem44", str(source), "-o", str(binary)],
            cwd=work, env=env, capture_output=True, text=True, timeout=30,
        )
        if compiled.returncode != 0:
            raise RuntimeError(
                "Pascal malloc/free program failed to link:\n"
                + compiled.stdout + compiled.stderr
            )
        run = subprocess.run(
            [staging / "lib/ack/em_int", str(binary)],
            cwd=work, env=env, capture_output=True, text=True, timeout=15,
        )
        if run.returncode != 0 or run.stdout != "malloc ok\nfree ok\n":
            raise RuntimeError(
                f"unexpected Pascal runtime output rc={run.returncode}: "
                f"stdout={run.stdout!r} stderr={run.stderr!r}"
            )

    print("Pascal malloc/free name conflicts passed")


if __name__ == "__main__":
    main()
