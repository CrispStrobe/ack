#!/usr/bin/env python3
"""Exercise table generator input limits and output isolation."""

from pathlib import Path
import subprocess
import tempfile


TOOLS = Path(".obj/util").resolve()


def run(tool, cwd, *args, source="", error=None):
    result = subprocess.run([TOOLS / tool, *args], input=source, cwd=cwd,
                            text=True, capture_output=True, timeout=5)
    if error is None:
        if result.returncode:
            raise SystemExit(f"{tool} rejected valid input: {result.stderr}")
    elif result.returncode != 1 or error not in result.stderr:
        raise SystemExit(f"{tool} expected rejection containing {error!r}, got "
                         f"{result.returncode}: {result.stderr}")
    return result.stdout


def check_ncgg(root):
    tool = "ncgg/+ncgg/ncgg"
    originals = [root / name for name in ("tables.c", "tables.h", "code", "lineset")]
    for path in originals:
        path.write_text("caller data")
    run(tool, root, "-o", error="-o requires")
    run(tool, root, "-o", "missing", error="missing")
    out = root / "table output"
    out.mkdir()
    run(tool, root, "-c", "-o", out.name, source="/***/ /* unfinished", error="unterminated comment")
    if list(out.iterdir()):
        raise SystemExit("ncgg left partial outputs after a scanner error")
    # Failure to open the second output must not remove an existing directory.
    (out / "tables.h").mkdir()
    run(tool, root, "-o", out.name, error="tables.h")
    if not (out / "tables.h").is_dir() or (out / "tables.c").exists():
        raise SystemExit("ncgg cleaned up a path it did not open or left a partial output")
    if any(not p.is_file() or p.read_text() != "caller data" for p in originals):
        raise SystemExit("ncgg changed files in its caller's directory")


def check_mcgg(root):
    # int, long, float and double already occupy bits 0 through 3.
    for count in (28, 29):
        attrs = " ".join(f"attr{i}" for i in range(count))
        source = f"REGISTERS\nr0 int {attrs};\nDECLARATIONS\nPATTERNS\n"
        run("mcgg/+mcgg/mcgg", root, "-o", "out.c", "-h", "out.h", source=source,
            error="too many register attributes" if count > 28 else None)
        if count == 28 and "attr27_ATTR (1U<<31)" not in (root / "out.h").read_text():
            raise SystemExit("mcgg did not emit the highest register attribute")


def check_mktab(root):
    tool = "opt/+mktab/mktab"
    identifier = '"' + "a" * 125 + '"'
    if identifier not in run(tool, root, source=identifier + "\n"):
        raise SystemExit("mktab truncated a valid pattern identifier")
    run(tool, root, source='"' + "a" * 126 + '"\n', error="pattern identifier too long")
    run(tool, root, source="loc $1==99999999999999999999999: inc\n", error="Number too big")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        for check in (check_ncgg, check_mcgg, check_mktab):
            check(Path(tmp))
            print(check.__name__, "passed")
