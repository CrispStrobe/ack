#!/usr/bin/env python3
"""Check compact EM rewrites on both optimizer paths, including 64-bit LDC."""

import argparse
from pathlib import Path
import subprocess


# Each case gives the input instructions, return width and expected instructions.
# None means that the optimizer must leave the original sequence intact.
CASES = {
    4: [
        ("ldl 0; ldc 65536; mli 8; ldc 65536; mli 8", 8, None),
        ("ldl 0; ldc 65536; mlu 8; ldc 65536; mlu 8", 8, None),
        ("ldl 0; ldc 65535; mlu 8; ldc 65535; mlu 8", 8, None),
        ("ldl 0; ldc 2147483647; adu 8; ldc 1; adu 8", 8, None),
        ("ldl 0; ldc -2147483648; adu 8; ldc 1; sbu 8", 8, None),
        ("ldl 0; ldc 40000; mli 8; ldc 40000; mli 8", 8, "ldl 0; ldc 1600000000; mli 8"),
        ("ldl 0; ldc 123; mlu 8; ldc 123; mlu 8", 8, "ldl 0; ldc 15129; mlu 8"),
        ("ldl 0; ldc 10; adu 8; ldc 20; adu 8", 8, "ldl 0; ldc 30; adu 8"),
        ("lol 0; loc 65536; mli 4; loc 65536; mli 4", 4, None),
        ("loc 2147483647; inc", 4, None),
        ("loc 1; loc 32; sli 4", 4, None),
        ("loc 128; loc -1; sru 4", 4, None),
        ("loc 1; loc 3; sli 4", 4, "loc 8"),
        ("loc 128; loc 3; sru 4", 4, "loc 16"),
        ("loc -8; loc 2; sri 4", 4, "loc -2"),
    ],
    2: [
        ("ldl 0; ldc 65535; mlu 4; ldc 65535; mlu 4", 4, "ldl 0; ldc -131071; mlu 4"),
    ],
}


def fixture(word, cases):
    lines = [f" mes 2,{word},{word}"]
    for index, (body, width, _) in enumerate(cases):
        lines.extend([f" exp $p{index}", f" pro $p{index},0"])
        lines.extend(" " + op for op in body.split("; "))
        lines.extend([f" ret {width}", " end 0"])
    return "\n".join(lines) + "\n"


def verify(path, cases):
    lines = [s.strip() for s in path.read_text().splitlines()]
    for index, (body, width, expected) in enumerate(cases):
        start = lines.index(f"pro $p{index},0") + 1
        end = lines.index("end 0", start)
        actual = [op for op in lines[start:end] if not op.startswith("mes ")]
        want = (expected or body).split("; ") + [f"ret {width}"]
        if actual != want:
            raise SystemExit(f"{path.name}: {body} expected {want}, got {actual}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path(".obj/em-opt-widths"))
    args = parser.parse_args()
    tools = args.staging.resolve() / "lib/ack"
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    def run(name, *paths):
        return subprocess.run([tools / name, *paths], check=True, stdout=subprocess.PIPE,
                              cwd=out, timeout=15).stdout

    for word, cases in CASES.items():
        source, compact = out / f"word{word}.e", out / f"word{word}.k"
        source.write_text(fixture(word, cases))
        run("em_encode", source, compact)
        for name in ("em_opt", "em_opt2"):
            binary = out / f"{name}-{word}.m"
            decoded = binary.with_suffix(".e")
            binary.write_bytes(run(name, compact))
            run("em_decode", binary, decoded)
            verify(decoded, cases)
            print(f"{name} word size {word}: {len(cases)} width checks passed")


if __name__ == "__main__":
    main()
