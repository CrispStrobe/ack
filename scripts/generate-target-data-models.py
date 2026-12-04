#!/usr/bin/env python3
"""Generate declared target layouts from the catalog and native descriptors."""

import argparse
import json
from pathlib import Path
import sys

from target_data_model import descriptor_data_model

ROOT = Path(__file__).resolve().parents[1]
BEGIN = "<!-- BEGIN GENERATED DATA MODELS -->"
END = "<!-- END GENERATED DATA MODELS -->"


def catalog_models(root=ROOT):
    catalog = json.loads((root / "wasm/targets.json").read_text())
    if catalog.get("schemaVersion") != 1 or not isinstance(catalog.get("targets"), dict):
        raise ValueError("unsupported target catalog")
    targets = catalog["targets"]
    maintained = {p.parent.name for p in (root / "plat").glob("*/build.py")}
    if set(targets) != maintained:
        raise ValueError("target catalog must describe every maintained platform")
    return {"schemaVersion": 1,
            "scope": "Declared default layouts; not execution or arithmetic qualification.",
            "targets": {name: descriptor_data_model(root, name) for name in sorted(targets)}}


def markdown(models):
    def layout(value):
        return "—" if value is None else str(value["bytes"]) + "/" + str(value["alignmentBytes"])

    lines = [BEGIN, "", "All sizes and alignments below are in **bytes**. C columns show",
             "`size/alignment`; `—` means the default driver does not explicitly select",
             "a long-long layout. EM columns show `word/pointer` sizes. These are source",
             "declarations, with arithmetic and execution support qualified separately.", "",
             "| Platform | Architecture | EM W/P | C short | C int | C long | C pointer | C long long | C float | C double | C long double |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for target, model in models["targets"].items():
        cells = [f"[`{target}`](../plat/{target}/descr)", f"`{model['architecture']}`",
                 f"{model['em']['wordBytes']}/{model['em']['pointerBytes']}"]
        cells += [layout(model["c"][name]) for name in
                  ("short", "int", "long", "pointer", "longLong", "float", "double", "longDouble")]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join([*lines, "", END])


def update_document(text, generated):
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise ValueError("data model document must have one generated section")
    before, remainder = text.split(BEGIN)
    _, after = remainder.split(END)
    return before + generated + after


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="write the source-bound metadata to stdout")
    mode.add_argument("--check", action="store_true", help="fail on documentation drift without writing")
    args = parser.parse_args(argv)
    try:
        models = catalog_models()
        if args.json:
            print(json.dumps(models, sort_keys=True, indent=2))
            return 0
        path = ROOT / "doc/TARGET-DATA-MODELS.md"
        original = path.read_text()
        generated = update_document(original, markdown(models))
        if args.check:
            if original != generated:
                print("target data model table is stale; run python3 scripts/generate-target-data-models.py", file=sys.stderr)
                return 1
            print(f"Declared data model table: {len(models['targets'])} targets match")
        else:
            path.write_text(generated)
        return 0
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
