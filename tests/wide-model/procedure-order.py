#!/usr/bin/env python3
"""Check ACK's procedure identity order independently of its text order."""

import argparse
from pathlib import Path
import subprocess

from loadfile import read_image

ROOT = Path(__file__).resolve().parents[2]

# $early gets ID 0 and assigns ID 1 to $late with its forward CAL. The
# entry has ID 2 but is the middle text fragment. Both callees produce
# distinct values; the entry checks each independently before returning 73.
SOURCE = """ mes 2,{word},{pointer}
 pro $early,0
 cal $late
 lfr {word}
 loc 11
 adi {word}
 ret {word}
{tail} end 0
 exp $_m_a_i_n
 pro $_m_a_i_n,{word}
 cal $early
 lfr {word}
 loc 34
 bne *1
 cal $late
 lfr {word}
 loc 23
 bne *2
 loc 73
 {finish}
1
 loc 81
 {finish}
2
 loc 82
 {finish}
 end {word}
 pro $late,0
 loc 23
 loc 0
 adi {word}
 ret {word}
 end 0
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=ROOT / ".obj/w2/staging")
    parser.add_argument("--em-int", type=Path, help="override the staged interpreter")
    parser.add_argument("--workdir", type=Path, default=ROOT / ".obj/procedure-order")
    opts = parser.parse_args()
    tools = opts.staging.resolve() / "lib/ack"
    runner = opts.em_int.resolve() if opts.em_int else tools / "em_int"
    for required in (runner, tools / "em_encode", tools / "em_ass"):
        if not required.is_file():
            print(f"SKIP missing {required}")
            return 77
    work = opts.workdir.resolve()
    work.mkdir(parents=True, exist_ok=True)

    def assemble(name, word, pointer, tail=""):
        wide = pointer == 8
        finish = f"ret {word}" if wide else "loc 1\n mon"
        (work / f"{name}.em").write_text(SOURCE.format(word=word, pointer=pointer,
                                                     finish=finish, tail=tail), encoding="ascii")
        subprocess.run([tools / "em_encode", f"{name}.em", f"{name}.k"],
                       cwd=work, check=True, timeout=10)
        subprocess.run([tools / "em_ass", *(["--wide"] if wide else []),
                        "-o", f"{name}.out", f"{name}.k"], cwd=work, check=True, timeout=10)
        return work / f"{name}.out"

    results = []

    def record(name, ok, detail):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")

    def check(name, image, mode, status, diagnostic=""):
        run = subprocess.run(["em_int", *mode, image.name], executable=runner,
                             cwd=work, capture_output=True, text=True, timeout=10)
        ok = (run.returncode == status and not run.stdout
              and (diagnostic in run.stderr if diagnostic else not run.stderr))
        record(name, ok, f"exit {run.returncode}, stdout {run.stdout!r}, stderr {run.stderr.strip()!r}")

    shared = ("--wide-shared",)
    for word, pointer in ((4, 8), (2, 2), (2, 4), (4, 4)):
        name = f"em{word}{pointer}"
        wide = pointer == 8
        image = assemble(name, word, pointer)
        raw = image.read_bytes()
        header, text, _, procs = read_image(raw)
        entry = header[5]
        offsets = [start for _, start in procs]
        record(f"{name}/layout", header[:2] == (word, pointer) and entry == 2
               and len(procs) == 3 and offsets[0] == 0 and 0 < offsets[2] < offsets[1] < len(text)
               and (not wide or text.endswith(bytes([198, 0, 0]))),  # ret 4 plus two pad bytes
               f"ENTRY={entry}, records={procs}, NTEXT={len(text)}, text={text.hex()}")
        check(f"{name}/entry-and-direct-calls", image, shared if wide else (), 73)
        if not wide:
            continue

        check("em48/default-mode", image, (), 1, "Bad pointersize in loadfile")
        check("em48/frozen-mode", image, ("--wide",), 1, "requires one entry procedure")

        # Alter only a header or descriptor field; the ordinary instruction
        # stream stays assembler-generated. Duplicate starts have no unique
        # fragment/identity mapping, even when neither is ENTRY.
        proctab = len(raw) - len(procs) * 2 * pointer

        def ep(pi):
            return proctab + (2 * pi + 1) * pointer

        for label, at, value, diagnostic in (
            ("duplicate-entry-start", ep(1), offsets[entry], "duplicate procedure text offset"),
            ("duplicate-nonentry-start", ep(1), offsets[0], "duplicate procedure text offset"),
            ("no-start-at-zero", ep(0), 1, "no procedure starts at text offset zero"),
            ("start-at-text-end", ep(1), len(text), "invalid procedure text offset"),
            ("entry-out-of-range", 16 + 3 * pointer, len(procs), "invalid procedure count, entry"),
        ):
            control = work / f"{label}.out"
            control.write_bytes(raw[:at] + value.to_bytes(pointer, "little") + raw[at + pointer:])
            check(label, control, shared, 1, diagnostic)

        control = assemble("nonfinal-zero-is-not-padding", word, pointer, " loc 0\n")
        check("nonfinal-zero-is-not-padding", control, shared, 1,
              "procedure must end at a return boundary")

    print(f"{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())