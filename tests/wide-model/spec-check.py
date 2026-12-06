#!/usr/bin/env python3
"""Check the wide-model specification against the tree (M3 artefact gate).

Four independent checks, no build required:

  1. ``h/out.h``: ``RELO8`` is 21 and collides with no other ``RELO*`` value;
     ``HF_WIDE`` shares no bit with ``HF_LINK``/``HF_8086``.
  2. ``doc/WIDE-EM-SPEC.md``: the pointer-sized mnemonic list in the marked
     block still equals the list derived from ``h/em_table``.
  3. ``lang/cem/libcc.ansi/headers/stdint.h``: a host compiler is asked to
     compile a size probe for four models (p=8/l=8, p=8/ll=8, p=4, p=2) and
     the resulting program must report the expected widths.
  4. ``p=8`` without an 8-byte ``long`` or ``long long`` must fail to
     compile (the header's ``#error``).

Exit status: 0 all checks pass, 1 a check failed, 77 no host compiler.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_H = ROOT / "h/out.h"
EM_TABLE = ROOT / "h/em_table"
SPEC = ROOT / "doc/WIDE-EM-SPEC.md"
STDINT_DIR = ROOT / "lang/cem/libcc.ansi/headers"

PROBE = """\
#include "stdint.h"
int main(void)
{
\tif (sizeof(size_t) != %(want)d) return 1;
\tif (sizeof(intptr_t) != %(want)d) return 2;
\tif (sizeof(uintptr_t) != %(want)d) return 3;
\tif (sizeof(ptrdiff_t) != %(want)d) return 4;
\tif (sizeof(ssize_t) != %(want)d) return 5;
\tif (INTPTR_MAX <= 0 || UINTPTR_MAX <= 0) return 6;
\treturn 0;
}
"""


def fail(message):
    print("FAIL: " + message)
    return False


def check_out_h():
    text = OUT_H.read_text()
    values = {name: int(value, 0) for name, value in
              re.findall(r"#\s*define\s+(RELO\w+)\s+(\d+)", text)}
    if values.get("RELO8") != 21:
        return fail("RELO8 is %r, expected 21" % values.get("RELO8"))
    others = {n: v for n, v in values.items() if n != "RELO8"}
    if values["RELO8"] in others.values():
        clash = [n for n, v in others.items() if v == values["RELO8"]]
        return fail("RELO8 collides with %s" % ", ".join(clash))
    flags = {name: int(value, 0) for name, value in
             re.findall(r"#\s*define\s+(HF_\w+)\s+(0x[0-9a-fA-F]+)", text)}
    for want in ("HF_LINK", "HF_8086", "HF_WIDE"):
        if want not in flags:
            return fail("%s missing from h/out.h" % want)
    if flags["HF_WIDE"] & (flags["HF_LINK"] | flags["HF_8086"]):
        return fail("HF_WIDE shares a bit with an existing flag")
    if "O_STAMP_WIDE" not in text:
        return fail("O_STAMP_WIDE missing from h/out.h")
    print("ok: h/out.h RELO8=21 unique, HF_WIDE=0x%04x disjoint"
          % flags["HF_WIDE"])
    return True


def derived_mnemonics():
    names = []
    for line in EM_TABLE.read_text().splitlines():
        if line.startswith("#") or not line.strip():
            continue
        fields = line.rstrip("\n").split("\t")
        if len(fields) != 3 or not re.fullmatch(r"[a-z][a-z0-9]{2}",
                                               fields[0]):
            continue
        if re.search(r"[-+]p", fields[2]):
            names.append(fields[0])
    return sorted(names)


def check_mnemonic_list():
    text = SPEC.read_text()
    match = re.search(
        r"<!-- BEGIN POINTER-SIZED MNEMONICS -->(.*?)"
        r"<!-- END POINTER-SIZED MNEMONICS -->", text, re.S)
    if not match:
        return fail("marked mnemonic block missing from the spec")
    documented = sorted(match.group(1).replace("```", " ").split())
    derived = derived_mnemonics()
    if documented != derived:
        missing = [m for m in derived if m not in documented]
        extra = [m for m in documented if m not in derived]
        return fail("mnemonic list drift: missing %s extra %s"
                    % (missing, extra))
    print("ok: spec lists %d pointer-sized mnemonics, equal to h/em_table"
          % len(derived))
    return True


def compile_and_run(cc, work, defines, want):
    source = work / ("probe_%d.c" % want)
    source.write_text(PROBE % {"want": want})
    exe = source.with_suffix(".bin")
    built = subprocess.run(
        [cc, "-O0", "-I", str(STDINT_DIR)] + defines +
        [str(source), "-o", str(exe)],
        capture_output=True, text=True)
    if built.returncode != 0:
        return fail("probe did not compile for %s: %s"
                    % (" ".join(defines), built.stderr.strip()[:400]))
    went = subprocess.run([str(exe)])
    if went.returncode != 0:
        return fail("probe %s reported width mismatch (exit %d)"
                    % (" ".join(defines), went.returncode))
    return True


def check_stdint(cc, work):
    base = ["-D_EM_WSIZE=4", "-D_EM_SSIZE=2", "-D_EM_FSIZE=4",
            "-D_EM_DSIZE=8"]
    cases = [
        (base + ["-D_EM_PSIZE=8", "-D_EM_LSIZE=8", "-D_EM_LLSIZE=8"], 8),
        (base + ["-D_EM_PSIZE=8", "-D_EM_LSIZE=4", "-D_EM_LLSIZE=8"], 8),
        (base + ["-D_EM_PSIZE=4", "-D_EM_LSIZE=8", "-D_EM_LLSIZE=8"], 4),
        (base + ["-D_EM_PSIZE=2", "-D_EM_LSIZE=8", "-D_EM_LLSIZE=8"], 2),
    ]
    for defines, want in cases:
        if not compile_and_run(cc, work, defines, want):
            return False
    # negative control: 8-byte pointers with no 8-byte integral type
    source = work / "probe_negative.c"
    source.write_text('#include "stdint.h"\nint main(void){return 0;}\n')
    built = subprocess.run(
        [cc, "-I", str(STDINT_DIR)] + base +
        ["-D_EM_PSIZE=8", "-D_EM_LSIZE=4", "-D_EM_LLSIZE=4",
         str(source), "-o", str(source.with_suffix(".bin"))],
        capture_output=True, text=True)
    if built.returncode == 0:
        return fail("p=8 without an 8-byte long/long long compiled; "
                    "the header's #error is not reachable")
    if "8-byte pointers require" not in built.stderr:
        return fail("p=8 refusal came from somewhere unexpected: %s"
                    % built.stderr.strip()[:300])
    print("ok: stdint.h selects 8/8/4/2-byte pointer types and refuses p=8 "
          "without an 8-byte integral type")
    return True


def main():
    ok = check_out_h()
    ok = check_mnemonic_list() and ok
    cc = os.environ.get("CC", "cc")
    if not shutil.which(cc.split()[0]):
        print("SKIP: no host compiler %r for the stdint.h checks" % cc)
        return 77 if ok else 1
    work = Path(tempfile.mkdtemp(prefix="wide-spec-"))
    try:
        ok = check_stdint(cc.split()[0], work) and ok
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
