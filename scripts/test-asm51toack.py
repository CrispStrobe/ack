#!/usr/bin/env python3
"""Intel ASM51 sources through scripts/asm51toack.py reproduce reference bytes
(I51-PLAN M5.1).

    test-asm51toack.py --staging <ack prefix> [--asm51 PATH]

For every source under mach/i51/tests/asm51 with an image beside it (.hex,
made by ASEM-51 or independently specified; see the README there): assemble it with asm51toack, and
require every byte of the expected image, and zeros (ORG padding) anywhere
else.

With --asm51 PATH (the independent clean-room assembler from
github.com/CrispStrobe/asm51), every source is also assembled by asm51 and
the check becomes three-way: ACK image == asm51 image == stored reference.
The byte-exact macro controls are checked against asm51 as well.

Independent macro controls also require exact bytes for quoted/literal
arguments, or a specific diagnostic and no artifact for malformed sources.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def image(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line.startswith(":") and line[7:9] == "00":
            n, addr = int(line[1:3], 16), int(line[3:7], 16)
            for i in range(n):
                out[addr + i] = int(line[9 + 2 * i:11 + 2 * i], 16)
    return out


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assemble(root, staging, src, out):
    out.unlink(missing_ok=True)
    argv = [sys.executable, "-I", str(root / "scripts/asm51toack.py"),
            "--staging", str(staging), str(src), "-o", str(out)]
    row = {"command": argv, "sourceSha256": sha256(src)}
    try:
        run = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        row.update(exitCode=run.returncode, stdout=run.stdout, stderr=run.stderr,
                   timedOut=False)
    except subprocess.TimeoutExpired as error:
        row.update(exitCode=None, stdout=str(error.stdout or ""),
                   stderr=str(error.stderr or ""), timedOut=True)
    if out.is_file():
        row.update(artifactSha256=sha256(out), image=image(out))
    return row


def asm51_image(asm51, src, out):
    """Assemble src with the independent asm51; (image, error)."""
    out.unlink(missing_ok=True)
    try:
        run = subprocess.run([str(asm51), "-x", "asm51", "-I", str(src.parent),
                              "-o", str(out), str(src)],
                             capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return None, "asm51 timed out"
    if run.returncode != 0 or not out.is_file():
        return None, f"asm51 failed: {run.stderr.strip()[-160:]}"
    return image(out), None


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--json", type=Path, help="write source-bound reference and macro receipts")
    p.add_argument("--asm51", type=Path,
                   help="also require the independent asm51 assembler's image to match")
    args = p.parse_args()
    args.staging = args.staging.resolve()
    fixture_dir = root / "mach/i51/tests/asm51"
    fixtures = sorted(fixture_dir.rglob("*.hex"))
    origins = {path: "independent" if path.relative_to(fixture_dir).parts[0] == "handmade"
               else "ASEM-51 V1.3" for path in fixtures}
    independent_count = sum(origin == "independent" for origin in origins.values())
    asem_count = len(fixtures) - independent_count
    macro_dir = root / "tests/asm51-macros"
    macro_cases = json.loads((macro_dir / "cases.json").read_text())["cases"]
    sources = [root / "scripts/asm51toack.py", Path(__file__).resolve(),
               root / "scripts/i51-aout2ihx.py", macro_dir / "cases.json",
               fixture_dir / "README"]
    report = {"schemaVersion": 1, "status": "failed",
              "scope": (f"{len(fixtures)} reference images ({asem_count} ASEM-51 V1.3, "
                        f"{independent_count} independently specified) plus {len(macro_cases)} "
                        "independent macro byte and malformed-source controls; no hardware execution claim."),
              "sourceRevision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
              "sourceSha256": {str(path.relative_to(root)): sha256(path) for path in sources},
              "nativeTools": {name: sha256(args.staging / name) for name in
                              ("lib/ack/stc12/as", "lib/ack/em_led", "bin/anm")},
              "referenceCases": [], "macroCases": []}
    if args.asm51:
        args.asm51 = args.asm51.resolve()
        report["asm51"] = {"path": args.asm51.name, "sha256": sha256(args.asm51)}
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for hexf in fixtures:
            src = next(s for s in hexf.parent.iterdir()
                       if s.stem == hexf.stem and s.suffix.lower() in (".a51", ".asm"))
            out = Path(tmp) / "out.ihx"
            row = assemble(root, args.staging, src, out)
            row.update(source=str(src.relative_to(root)),
                       reference=str(hexf.relative_to(root)), referenceSha256=sha256(hexf),
                       referenceOrigin=origins[hexf],
                       passed=False)
            report["referenceCases"].append(row)
            name = src.relative_to(root / "mach/i51/tests/asm51")
            if row["exitCode"] != 0 or not out.is_file():
                print(f"{name}: FAIL: {row['stderr'].strip()[-160:]}")
                bad += 1
                continue
            want, got = image(hexf), row["image"]
            wrong = [a for a, b in want.items() if got.get(a) != b]
            extra = [a for a, b in got.items() if a not in want and b != 0]
            if wrong or extra:
                a = (wrong or extra)[0]
                print(f"{name}: FAIL at 0x{a:04x}: reference {want.get(a)}, ACK {got.get(a)}")
                bad += 1
                continue
            if args.asm51:
                theirs, err = asm51_image(args.asm51, src, Path(tmp) / "asm51.hex")
                row["asm51Passed"] = theirs == want
                if err or theirs != want:
                    diff = err or "image differs from the reference at 0x%04x" % min(
                        a for a in set(want) | set(theirs) if want.get(a) != theirs.get(a))
                    print(f"{name}: FAIL: {diff}")
                    bad += 1
                    continue
            row["passed"] = True
        reference_bad = bad
        for case in macro_cases:
            src = macro_dir / case["source"]
            out = Path(tmp) / "macro.ihx"
            row = assemble(root, args.staging, src, out)
            row.update(id=case["id"], source=str(src.relative_to(root)), passed=False)
            if "expectedHex" in case:
                row["expectedHex"] = case["expectedHex"]
                expected = dict(enumerate(bytes.fromhex(case["expectedHex"])))
                row["passed"] = (row["exitCode"] == 0 and not row["timedOut"]
                                 and row.get("image") == expected)
                if row["passed"] and args.asm51:
                    theirs, err = asm51_image(args.asm51, src, Path(tmp) / "asm51.hex")
                    row["asm51Passed"] = row["passed"] = theirs == expected
                    if err:
                        print(f"macro/{case['id']}: {err}")
            else:
                row["expectedDiagnostic"] = case["reject"]
                row["passed"] = (row["exitCode"] == 1 and not row["timedOut"]
                                 and case["reject"] in row["stderr"] and not out.exists())
            report["macroCases"].append(row)
            if not row["passed"]:
                bad += 1
                print(f"macro/{case['id']}: FAIL: {row['stderr'].strip()[-160:]}")
    report["summary"] = {"referenceTotal": len(fixtures), "referencePassed": len(fixtures) - reference_bad,
                         "macroTotal": len(macro_cases), "macroPassed": len(macro_cases) - (bad - reference_bad)}
    if report["sourceSha256"] != {str(path.relative_to(root)): sha256(path) for path in sources}:
        raise RuntimeError("converter or harness changed during qualification")
    if report["nativeTools"] != {name: sha256(args.staging / name) for name in report["nativeTools"]}:
        raise RuntimeError("native assembler tools changed during qualification")
    report["status"] = "passed" if bad == 0 else "failed"
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{len(fixtures) - reference_bad}/{len(fixtures)} reference images matched "
          f"({asem_count} ASEM-51, {independent_count} independently specified)"
          + (" by both ACK and asm51" if args.asm51 else ""))
    print(f"{report['summary']['macroPassed']}/{len(macro_cases)} independent macro controls passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
