#!/usr/bin/env python3
"""Build the Eater C fixtures twice and compare ROMs and VIA execution."""
import argparse
import json
from pathlib import Path

import run as kit


def replay(args, programs, directory):
    options = ["--staging", args.staging, "--platform", "eater65c02",
               "--opt", args.opt, "--output", str(directory), "--timeout", "15"]
    if args.bw_board:
        options.extend(["--bw-board", args.bw_board])
    for name in programs:
        options.extend(["--program", name])
    if kit.main(options):
        raise SystemExit(f"Eater replay failed in {directory}")

    receipt = json.loads((directory / "eater65c02.json").read_text())
    rows = {}
    for row in receipt["programs"]:
        name = row["name"]
        if row["status"] != "passed" or not row["run"]["eot"]:
            raise SystemExit(f"{name} did not complete")
        metrics = row["measurements"]
        if metrics["romBytes"] != 32768:
            raise SystemExit(f"{name} needs a full 32 KiB ROM")
        rows[name] = {
            "rom": row["artifact"]["sha256"],
            "stdoutHex": row["run"]["stdoutHex"],
            "stackProbe": metrics.get("stackProbe"),
            **{key: metrics[key] for key in ("romBytes", "ramBytes", "cycles",
                "heapEnd", "hardwareStackBytes", "softwareStackBytes")},
        }
    if set(rows) != set(programs):
        raise SystemExit("incomplete Eater matrix")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, help="installed ACK SDK")
    parser.add_argument("--bw-board", help="cw-board checkout (defaults to BW_BOARD)")
    parser.add_argument("--output", type=Path, default=Path(".obj/eater-smoke"))
    parser.add_argument("--opt", choices=["0", "1"], default="0")
    parser.add_argument("--full", action="store_true", help="repeat every C fixture")
    args = parser.parse_args()
    programs = ["c/hello42", "c/hello48"]
    if args.full:
        programs = ["c/" + p["source"].stem for p in kit.discover() if p["language"] == "c"]
    first = replay(args, programs, args.output / "first")
    second = replay(args, programs, args.output / "second")
    for name in programs:
        if first[name] != second[name]:
            raise SystemExit(f"{name} changed between builds: {first[name]} vs {second[name]}")
    if first["c/hello42"]["rom"] == first["c/hello48"]["rom"]:
        raise SystemExit("42 to 48 edit did not change the ROM")
    for number in ("42", "48"):
        row = first["c/hello" + number]
        if bytes.fromhex(row["stdoutHex"]) != (number + "\n").encode():
            raise SystemExit(f"unexpected serial bytes for hello{number}")
    print(f"{len(first)} reproducible ROMs and runs, 42 to 48 edit passed")


if __name__ == "__main__":
    main()
