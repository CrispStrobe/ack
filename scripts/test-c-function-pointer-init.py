#!/usr/bin/env python3
"""Check that a C global initializer does not silently drop a function offset."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


SOURCE = """\
void f(void) {}
char *g = (char *)f + 11;

int main(void)
{
\tchar *h = g - 11;
\treturn h == (char *)f ? 0 : 1;
}
"""

ACCEPTED = """\
void f(void) {}
char *g = (char *)f;
void (*fp)(void) = f;

int main(void)
{
\treturn (g != 0 && fp != 0) ? 0 : 1;
}
"""


def compile(ack, staging, work, source, name, platform):
    path = work / (name + ".c")
    path.write_text(source)
    env = dict(os.environ, ACKDIR=str(staging))
    return subprocess.run(
        [ack, "-m" + platform, "-c", str(path), "-o", str(work / (name + ".o"))],
        cwd=work, env=env, capture_output=True, text=True, timeout=30,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--platform", default="em44")
    args = parser.parse_args()
    staging = args.staging.resolve()
    ack = staging / "bin/ack"

    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        rejected = compile(ack, staging, work, SOURCE, "offset", args.platform)
        diagnostics = rejected.stdout + rejected.stderr
        if rejected.returncode == 0 or "illegal initialization constant" not in diagnostics:
            raise RuntimeError(
                "function pointer with offset was not rejected:\n" + diagnostics
            )

        accepted = compile(ack, staging, work, ACCEPTED, "plain", args.platform)
        if accepted.returncode != 0:
            raise RuntimeError(
                "plain function pointer initializer was rejected:\n"
                + accepted.stdout + accepted.stderr
            )

    print("C function-pointer initializer offset rejection passed")


if __name__ == "__main__":
    main()
