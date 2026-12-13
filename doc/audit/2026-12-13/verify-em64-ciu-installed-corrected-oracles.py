#!/usr/bin/env python3
"""Independently verify retained CIU native qualification, without rebuilding.

Recomputes oracles from recorded bytes rather than importing the test suite;
checks source/compact/image hashes and matches runtime contracts to observed
native results. This does not authenticate a downloaded archive or CI run.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

MODELS = {"em22": (2, 2), "em24": (2, 4), "em44": (4, 4)}
FRA_WARNING = "Returned function result may be garbled"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique(values, key, label):
    result = {}
    for row in values:
        value = row[key]
        need(value not in result, f"duplicate {label}: {value}")
        result[value] = row
    return result


def retained(root, name):
    need(isinstance(name, str) and not Path(name).is_absolute(), "absolute retained path")
    path = (root / name).resolve()
    need(path.is_relative_to(root) and path.is_file(), f"missing/escaping path: {name}")
    return path


def verify(path, verify_tools=False):
    path = path.resolve()
    root = path.parent
    report = json.loads(path.read_text())
    need(report["status"] == "passed", "report did not pass")
    need(report["sourceCheckout"] == report["sourceAtEnd"], "source changed during run")
    fixtures = unique(report["fixtures"], "name", "fixture")
    cases = unique(report["runtimeCases"], "name", "runtime case")
    checks = unique(report["checks"], "name", "check")
    need(fixtures and cases and checks, "empty result set")
    routes, models, file_hashes, image_hashes = Counter(), Counter(), {}, {}

    for name, fixture in fixtures.items():
        model = name.split("-", 1)[0]
        need(model in MODELS, f"unknown model: {name}")
        need(fixture["route"] in ("plain", "em_opt", "em_opt2"), f"unknown route: {name}")
        need(name.endswith("-" + fixture["route"]), f"route/name mismatch: {name}")
        for field in ("source", "compact", "image"):
            file = retained(root, fixture[field])
            actual = digest(file)
            need(actual == fixture[field + "Sha256"], f"{field} digest mismatch: {name}")
            file_hashes[fixture[field]] = actual
        data = retained(root, fixture["image"]).read_bytes()
        need(len(data) >= 16 and data[:2] == b"\xad\x0e", f"invalid EM image: {name}")
        image_model = tuple(int.from_bytes(data[i:i+2], "little") for i in (8, 10))
        need(image_model == MODELS[model], f"image model mismatch: {name}")
        need(bool(int.from_bytes(data[2:4], "little") & 1) == fixture["checked"],
             f"image TEST bit mismatch: {name}")
        need(name in checks and checks[name]["pass"] is True, f"missing/failed candidate: {name}")
        need(checks[name]["stdoutHex"] == "", f"unexpected candidate stdout: {name}")
        warning = checks[name].get("expectedFraWarning")
        if warning is not None:
            need(type(warning) is bool, f"bad FRA expectation: {name}")
            need((FRA_WARNING in checks[name]["messages"]) == warning, f"FRA mismatch: {name}")
        if name not in cases:
            need("-fra-" in name and warning is not None, f"unclassified non-public fixture: {name}")
            need(checks[name]["status"] == 0 and checks[name]["stderr"] == "", f"FRA result: {name}")
        routes[fixture["route"]] += 1
        models[model] += 1
        image_hashes[name] = fixture["imageSha256"]

    masks, fatal_masks = Counter(), Counter()
    for name, case in cases.items():
        need(name in fixtures, f"runtime case without fixture: {name}")
        need(case["model"] == name.split("-", 1)[0], f"case model mismatch: {name}")
        for field in ("image", "imageSha256"):
            need(case[field] == fixtures[name][field], f"case {field} mismatch: {name}")
        check = checks[name]
        mask = case.get("expectIgnoreMask")
        need(type(mask) is int and 0 <= mask <= 0xffff, f"missing/invalid explicit ignore mask: {name}")
        masks[str(mask)] += 1
        if case["expectStatus"] == 1 and not case["expectStderrEmpty"]:
            fatal_masks[str(mask)] += 1
        need(check["status"] == case["expectStatus"], f"case status mismatch: {name}")
        need(check["stdoutHex"] == case["expectStdoutHex"], f"case stdout mismatch: {name}")
        if case["expectStderrEmpty"]:
            need(check["stderr"] == "", f"case stderr not empty: {name}")
        else:
            need(case["expectStderrIncludes"] in check["stderr"], f"case diagnostic mismatch: {name}")

    baseline = Counter()
    for name, check in checks.items():
        need(check["pass"] is True, f"failed check: {name}")
        if name in fixtures:
            continue
        need(name.endswith("-baseline") and name[:-9] in fixtures, f"orphan check: {name}")
        fixture_name = name[:-9]
        old_refusal = ("-ciu-4-to-8-checked-" in fixture_name or
                       fixture_name.startswith("em44-direct-ldc-control-"))
        want = 1 if old_refusal else 0
        need(check["status"] == want and check["stdoutHex"] == "", f"predecessor result: {name}")
        need("Illegal instruction" in check["stderr"] if old_refusal else check["stderr"] == "",
             f"predecessor diagnostic: {name}")
        baseline["eightByteRefusal" if "-ciu-4-to-8-checked-" in fixture_name else
                 "legacyWidthAlias" if "-invalid-3-to-14-" in fixture_name else
                 "directLdcControl" if "-direct-ldc-control-" in fixture_name else
                 "unchangedNarrow"] += 1

    oracle_rows, frontend_rows = 0, 0
    for group, rows in report["oracles"].items():
        model = group.split("-", 1)[0]
        word = MODELS[model][0]
        need(any(group + "-" + route in fixtures for route in routes), f"unexecuted oracle group: {group}")
        for row in rows:
            src, dst = row["sourceSize"], row["destSize"]
            need(src in (word, 4, 8) and dst in (word, 4, 8), f"illegal oracle widths: {group}")
            source = bytes.fromhex(row["operandHex"])
            expected = bytes.fromhex(row["expectedHex"])
            need(len(source) == src and len(expected) == dst, f"oracle byte widths: {group}")
            operand = int(row["operand"])
            need(int.from_bytes(source, "little", signed=True) == operand, f"signed source: {group}")
            octets = [source[i] if i < src else 0 for i in range(dst)]
            unsigned = sum(byte << (8 * i) for i, byte in enumerate(octets))
            need(unsigned == int(row["result"]) and expected == bytes(octets), f"raw oracle: {group}")
            if "frontendResult" in row:
                need(dst >= src, f"frontend group narrows: {group}")
                extension = 255 if source[-1] & 128 else 0
                octets = [source[i] if i < src else extension for i in range(dst)]
                frontend = sum(byte << (8 * i) for i, byte in enumerate(octets))
                need(frontend == int(row["frontendResult"]) and
                     bytes(octets) == bytes.fromhex(row["frontendExpectedHex"]), f"frontend oracle: {group}")
                frontend_rows += 1
            oracle_rows += 1

    for name, expected in report["tools"].items():
        need(re.fullmatch(r"[0-9a-f]{64}", expected), f"invalid tool fingerprint: {name}")
        if verify_tools:
            need(Path(name).is_file() and digest(Path(name)) == expected, f"tool changed: {name}")
    core_files = [str(file.relative_to(root)) for file in root.rglob("int.core")]
    need(not core_files, f"retained native core files: {core_files}")
    return {"status": "passed", "report": str(path), "reportSha256": digest(path),
            "source": report["sourceCheckout"], "checks": len(checks),
            "fixtures": len(fixtures), "runtimeContracts": len(cases),
            "fraControls": len(fixtures) - len(cases), "predecessorChecks": sum(baseline.values()),
            "predecessorKinds": dict(baseline), "oracleProfiles": len(report["oracles"]),
            "rawOracleRows": oracle_rows, "frontendOracleRows": frontend_rows,
            "verifiedRetainedFiles": len(file_hashes), "fixtureRoutes": dict(routes),
            "fixtureModels": dict(models), "toolsVerifiedLocally": verify_tools,
            "explicitIgnoreMaskContracts": dict(masks),
            "fatalIgnoreMaskContracts": dict(fatal_masks),
            "imageHashes": image_hashes,
            "scope": "Independent native report/oracle/file verification; archive and CI provenance remain separate."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--verify-tools", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results = [verify(path, args.verify_tools) for path in args.reports]
    if args.output:
        args.output.write_text(json.dumps({"status": "passed", "reports": results}, indent=2) + "\n")
    print(json.dumps([{key: value for key, value in result.items()
                      if key not in ("source", "imageHashes")} for result in results], indent=2))


if __name__ == "__main__":
    main()
