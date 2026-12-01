#!/usr/bin/env python3
"""Generate a real Algol runtime model's Pascal objects as portable EM.

The host tools are genuine EM24/EM44 CPEM and tailor images run by the native EM
interpreter. Each model has little- and big-endian target bitmap layouts.
Ordinary ACK library rules then compile these sources for each platform.
"""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from lang.a68s.models import MODELS
SOURCE = ROOT / "lang/a68s/liba68s"
BASE = "101 2 103 104 105 111 21 122 123 124 125 32 41 150 151 152 153 154 155 161 112 13 119"


def source_groups():
    makefile = (SOURCE / "Makefile").read_text().replace("\\\n", " ")
    return {name: re.search(r"^" + name + r"=(.*)$", makefile, re.M).group(1).split()
            for name in ("GFILES", "PFILES", "OPFILES", "SPFILES", "TFILES", "CFILES", "EFILES")}


def pascal_sources():
    groups = source_groups()
    return sum((groups[name] for name in ("GFILES", "PFILES", "OPFILES", "SPFILES", "TFILES")), []) + ["run68g.p"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=tuple(MODELS), default="44")
    parser.add_argument("--ackdir", type=Path, required=True)
    parser.add_argument("--frontend", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--endian", choices=("little", "big"), required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    args = parser.parse_args()
    profile = MODELS[args.model]
    base = BASE.rsplit("112 13 119", 1)[0] + profile["selectors"]
    for key in ("ackdir", "frontend", "runner", "workdir"):
        setattr(args, key, getattr(args, key).resolve())
    out = args.workdir
    out.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"ACKDIR": str(args.ackdir)}

    def run(command, data=None):
        result = subprocess.run([str(x) for x in command], input=data, capture_output=True,
                                cwd=out, env=env, timeout=60)
        if result.returncode:
            raise RuntimeError("command failed: " + " ".join(str(x) for x in command)
                               + "\n" + result.stderr.decode(errors="replace")
                               + result.stdout.decode(errors="replace"))
        return result.stdout

    def tailor(name, flags=""):
        errors = out / (name + ".tailor.err")
        data = run([args.runner, args.frontend / "tailor", SOURCE / name, errors],
                   (base + " " + flags + " 300\n").encode())
        if errors.read_bytes():
            raise RuntimeError(name + ": " + errors.read_text())
        return data

    (out / "rundecs.h").write_bytes(tailor("rundecs.p"))
    (out / "rundecsg.h").write_bytes(tailor("rundecs.p", "71"))
    for name in pascal_sources():
        stem = Path(name).stem
        data = b'#include "rundecsg.h"\n' + (SOURCE / name).read_bytes() if name == "run68g.p" else tailor(name)
        pascal = out / name
        pascal.write_bytes(data)
        expanded = run([args.ackdir / "lib/ack/cpp.ansi", "-P",
                        "-DACK_A68_BIG_ENDIAN=" + str(int(args.endian == "big")),
                        "-I" + str(out), pascal])
        errors = out / (stem + ".err")
        errors.write_text("".join(str(size) + "\n" for size in profile["sizes"]) + name + "\ne1.\n")
        compact = out / (stem + ".k")
        run([args.runner, args.frontend / ("cpem-em" + args.model), compact, errors], expanded)
        if errors.read_bytes():
            raise RuntimeError(name + ": " + errors.read_text())
        optimized = out / (stem + ".m")
        optimized.write_bytes(run([args.ackdir / "lib/ack/em_opt", profile["optimizer"], compact]))
        decoded = run([args.ackdir / "lib/ack/em_decode", optimized])
        decoded = decoded.replace(b"$m_a_i_n", b"$_m_a_i_n").replace(b"$_ini", b"$_c68ini")
        if name == "run68g.p":
            decoded, count = re.subn(br' exp \$_m_a_i_n\n pro \$_m_a_i_n,.*? end [^\n]*\n',
                                     b'', decoded, flags=re.S)
            if count != 1:
                raise RuntimeError("expected exactly one dummy Pascal runtime main")
        (out / (stem + ".e")).write_bytes(decoded)
    (out / "globale.e").write_bytes((SOURCE / "globale.e").read_bytes().replace(b"$_ini", b"$_c68ini"))


if __name__ == "__main__":
    main()
