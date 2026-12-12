#!/usr/bin/env python3
"""Rebuild the generated ctype members under two OBJ paths and compare libc.a."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CTYPE = Path("lang/cem/libcc.ansi/core/ctype")
NAMES = ("ctype_tab isalnum isalpha iscntrl isdigit isgraph islower isprint "
         "ispunct isspace isupper isxdigit isascii").split()
PROGRAM = r"""#include <ctype.h>
#include <stdio.h>
extern int (isascii)(int);
int main(void)
{
    /* Parentheses call the generated functions instead of the macros. */
    if (!((isalnum)('4') && (isalpha)('Z') && (iscntrl)(0) && (isdigit)('7') &&
          (isgraph)('!') && (islower)('z') && (isprint)(' ') && (ispunct)('.') &&
          (isspace)('\n') && (isupper)('T') && (isxdigit)('a') && (isascii)(127)))
        return 1;
    puts(__FILE__);
    return 0;
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true",
                        help="compare with an older SDK containing OBJ paths in ms_src")
    args = parser.parse_args()
    staging = args.staging.resolve()
    ack = staging / "bin/ack"

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        def run(*command, data=None):
            return subprocess.run(command, cwd=work, env=dict(os.environ, ACKDIR=str(staging)),
                                  input=data, stdout=subprocess.PIPE, check=True, timeout=30).stdout

        run("cc", "-DUNREACHABLE_CODE=", ROOT / "util/cmisc/tabgen.c", "-o", "tabgen")
        roots = [Path(".obj"), Path(".obj/wasm/native")]
        for base in roots:
            (work / base).mkdir(parents=True)
            run("sh", ROOT / CTYPE / "genfiles", base)
            table = run(work / "tabgen", "-f" + str(ROOT / CTYPE / "char.tab"))
            (work / base / "ctype_tab.c").write_bytes(table)
        (work / "user").mkdir()
        (work / "user/check.c").write_text(PROGRAM)

        for platform in ("em22", "em24", "em44", "emvm"):
            archive = staging / "share/ack" / platform / "libc.a"
            flags = ["-m" + platform, "-O"]
            for name in NAMES:
                member = name + ".o"
                label = platform + "/" + member
                for base in roots:
                    run(ack, *flags, "-LIB", "-c", "-o", base / (name + ".m"), base / (name + ".c"))
                a, b = [(work / base / (name + ".m")).read_bytes() for base in roots]
                if a != b:
                    raise RuntimeError(label + " differs across OBJ paths")
                template = CTYPE / ("char.tab" if name == "ctype_tab" else "genfiles")
                lines = (ROOT / template).read_text().splitlines()
                last = next(i for i, line in enumerate(lines) if "#line " in line)
                decoded = run(staging / "lib/ack/em_decode", data=a).splitlines()
                if decoded[-1] != f" mes 4,{last},'{template.as_posix()}\\000'".encode():
                    raise RuntimeError(label + " has the wrong template source record")
                installed = run(staging / "bin/aal", "p", archive, member)
                if args.baseline:
                    old = run(staging / "lib/ack/em_decode", data=installed).splitlines()
                    if (old[:-1] != decoded[:-1] or not old[-1].startswith(b" mes 4,")
                            or not old[-1].endswith(f"/{name}.c\\000'".encode())):
                        raise RuntimeError(label + " differs outside the original source record")
                elif a != installed:
                    raise RuntimeError(label + " differs from staged libc.a")

            # Supply these members directly, so the staged libc cannot mask a bad rebuild.
            images = []
            for base in roots:
                image = base / "check.out"
                run(ack, *flags, "user/check.c", *(base / (n + ".m") for n in NAMES), "-o", image)
                images.append((work / image).read_bytes())
                if platform != "emvm":
                    if run(staging / "lib/ack/em_int", image) != b"user/check.c\n":
                        raise RuntimeError(platform + " unexpected __FILE__ output")
            if images[0] != images[1]:
                raise RuntimeError(platform + " linked image differs across OBJ paths")
            print(platform, "13 generated members and linked image match",
                  "(link only)" if platform == "emvm" else "(execution passed)")


if __name__ == "__main__":
    main()
