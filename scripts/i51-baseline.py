#!/usr/bin/env python3
"""Gate i51 code size and speed against a checked-in baseline.

Compares the JSON written by `scripts/i51-sweep.py --json` (per-test ACK and
SDCC bytes and cycles) and, optionally, the `qualification.json` written by
`scripts/test-i51-languages.py` (image bytes per target/language/fixture)
against tests/i51/baseline.json.  It fails when

  * a test that passed in the baseline no longer passes;
  * ACK bytes grow by more than --bytes (default 8);
  * ACK cycles grow by more than --cycles-pct percent (default 0.5) and more
    than --cycles-abs cycles (default 64); emu8051 is cycle-exact, so the
    slack only lets trivial code motion through;
  * ACK becomes larger than SDCC on a test both pass (it was not before);
  * a language-matrix image grows by more than --bytes, or a passing cell
    stops passing.

Improvements and new tests are listed but do not fail.  To accept a change
on purpose, rerun with --update, which rewrites the baseline from the given
results; commit the new baseline with the change that caused it:

  python3 scripts/i51-baseline.py --sweep .obj/i51-sweep.json \\
      --languages .obj/i51-languages/qualification.json --update

In CI the JSON files are in the `ack-i51-baseline-<sha>` artifact.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "tests/i51/baseline.json"


def status(v):
    return v[0] if isinstance(v, list) else v


def load_sweep(path):
    data = json.loads(path.read_text())
    tests = {}
    for r in data["rows"]:
        t = {"ack": status(r["ack"]), "sdcc": status(r["sdcc"])}
        for k in ("ackBytes", "ackCycles", "sdccBytes", "sdccCycles"):
            if r.get(k) is not None:
                t[k] = r[k]
        tests[r["test"]] = t
    return {"plat": data.get("plat"), "tests": tests}


def load_languages(path):
    cells = {}
    for c in json.loads(path.read_text())["cells"]:
        if c.get("negativeControl"):
            continue
        name = f"{c['target']}-{c['language']}-{c['fixture']}"
        cells[name] = {"result": c["result"]}
        if c.get("imageBytes") is not None:
            cells[name]["imageBytes"] = c["imageBytes"]
    return cells


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sweep", type=Path, required=True, help="i51-sweep.py --json output")
    p.add_argument("--languages", type=Path, help="test-i51-languages.py qualification.json")
    p.add_argument("--baseline", type=Path, default=BASELINE)
    p.add_argument("--bytes", type=int, default=8, help="allowed growth in bytes")
    p.add_argument("--cycles-pct", type=float, default=0.5, help="allowed cycle growth, percent")
    p.add_argument("--cycles-abs", type=int, default=64, help="allowed cycle growth, absolute")
    p.add_argument("--update", action="store_true", help="rewrite the baseline and exit 0")
    args = p.parse_args()

    new = {"sweep": load_sweep(args.sweep)}
    if args.languages:
        new["languages"] = load_languages(args.languages)

    if args.update:
        old = json.loads(args.baseline.read_text()) if args.baseline.exists() else {}
        if "languages" not in new and "languages" in old:
            new["languages"] = old["languages"]
        args.baseline.parent.mkdir(parents=True, exist_ok=True)
        args.baseline.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n")
        print(f"wrote {args.baseline}")
        return 0

    base = json.loads(args.baseline.read_text())
    bad, rows = [], []

    def d(a, b):
        return "-" if a is None or b is None else f"{b - a:+d}"

    bt, nt = base["sweep"]["tests"], new["sweep"]["tests"]
    for name in sorted(set(bt) | set(nt)):
        b, n = bt.get(name), nt.get(name)
        if b is None:
            rows.append((name, "new", "-", n.get("ackBytes"), "-", n.get("ackCycles"), "", ""))
            continue
        if n is None:
            why = "missing" if b["ack"] == "pass" else ""
            if why:
                bad.append(name)
            rows.append((name, b["ack"], "gone", b.get("ackBytes"), "-", b.get("ackCycles"), "-", why))
            continue
        why = []
        if b["ack"] == "pass" and n["ack"] != "pass":
            why.append(f"ack {b['ack']} -> {n['ack']}")
        bb, nb = b.get("ackBytes"), n.get("ackBytes")
        bc, nc = b.get("ackCycles"), n.get("ackCycles")
        if bb is not None and nb is not None and nb - bb > args.bytes:
            why.append(f"bytes +{nb - bb} > +{args.bytes}")
        if (bc is not None and nc is not None and nc - bc > args.cycles_abs
                and nc - bc > bc * args.cycles_pct / 100):
            why.append(f"cycles +{nc - bc} (+{100 * (nc - bc) / bc:.1f}%)")
        if n["ack"] == "pass" and n["sdcc"] == "pass" and nb is not None and nb > n["sdccBytes"]:
            was = (b["ack"] == "pass" and b["sdcc"] == "pass" and bb is not None
                   and bb > b.get("sdccBytes", 1 << 30))
            if not was:
                why.append(f"ACK {nb} > SDCC {n['sdccBytes']} bytes")
        if why:
            bad.append(name)
        if why or nb != bb or nc != bc or b["ack"] != n["ack"]:
            st = n["ack"] if b["ack"] == n["ack"] else f"{b['ack']}->{n['ack']}"
            rows.append((name, st, bb, nb, bc, nc, d(bb, nb), "; ".join(why)))

    lrows = []
    if "languages" in new and "languages" in base:
        bl, nl = base["languages"], new["languages"]
        for name in sorted(set(bl) | set(nl)):
            b, n = bl.get(name), nl.get(name)
            if b is None:
                lrows.append((name, n["result"], "-", n.get("imageBytes"), "-", "new"))
                continue
            if n is None:
                if b["result"] == "pass":
                    bad.append(name)
                lrows.append((name, b["result"], b.get("imageBytes"), "-", "-",
                              "missing" if b["result"] == "pass" else ""))
                continue
            why = []
            if b["result"] == "pass" and n["result"] != "pass":
                why.append(f"{b['result']} -> {n['result']}")
            bb, nb = b.get("imageBytes"), n.get("imageBytes")
            if bb is not None and nb is not None and nb - bb > args.bytes:
                why.append(f"bytes +{nb - bb} > +{args.bytes}")
            if why:
                bad.append(name)
            if why or bb != nb or b["result"] != n["result"]:
                lrows.append((name, n["result"], bb, nb, d(bb, nb), "; ".join(why)))

    def table(head, body):
        if not body:
            return
        print("| " + " | ".join(head) + " |")
        print("|" + "---|" * len(head))
        for r in body:
            print("| " + " | ".join("-" if v is None else str(v) for v in r) + " |")
        print()

    print(f"## i51 size/speed gate (tolerance +{args.bytes} B, "
          f"+{args.cycles_pct}% and +{args.cycles_abs} cycles)\n")
    if rows:
        print(f"Parity sweep ({new['sweep']['plat']}), changed tests:\n")
        table(("test", "ACK", "base bytes", "bytes", "base cycles", "cycles", "Δ bytes", "regression"),
              rows)
    else:
        print("Parity sweep: no change from the baseline.\n")
    if "languages" in new:
        if lrows:
            print("Language matrix, changed cells:\n")
            table(("cell", "result", "base bytes", "bytes", "Δ bytes", "regression"), lrows)
        else:
            print("Language matrix: no change from the baseline.\n")

    cmd = ("python3 scripts/i51-baseline.py --sweep .obj/i51-sweep.json "
           "--languages .obj/i51-languages/qualification.json --update")
    if bad:
        print(f"**FAIL**: {len(bad)} regression(s): {', '.join(bad)}\n")
        print("If the change is intended, regenerate and commit the baseline:\n")
        print(f"    {cmd}\n")
        print("(the inputs are in this run's `ack-i51-baseline-<sha>` artifact; "
              "download it into .obj/ or run the sweep locally first)")
        return 1
    if rows or lrows:
        print("No regression. To record the changes above as the new baseline:\n")
        print(f"    {cmd}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
