#!/usr/bin/env python3
"""Audit CIU fixture mask contracts and transient native fatal core headers.

No suite helpers are imported. Historical reports remain unchanged. Core memory
is never copied into retained evidence; only its length/digest and numeric mask
are recorded, and each transient core is removed even when validation fails.
"""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

MODELS = {"em22": (2, 2), "em24": (2, 4), "em44": (4, 4)}
CORE_FIELDS = ("wsize psize ML HB DB NProc PI PC HP SP LB AB ES ES_def "
               "OnTrap IgnMask TrapPI FRASize FRA_def HL SL").split()
FATAL = {"Illegal instruction", "Integer overflow", "Conversion error"}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def indexed(rows):
    result = {row["name"]: row for row in rows}
    need(len(result) == len(rows), "duplicate fixture/check name")
    return result


def retained(root, name):
    need(isinstance(name, str) and not Path(name).is_absolute(), "absolute retained path")
    path = (root / name).resolve()
    need(path.is_relative_to(root) and path.is_file(), "missing or escaping fixture path")
    return path


def read_core_header(path):
    fields = {}
    with path.open("rb") as stream:
        for field in CORE_FIELDS:
            line = stream.readline(128)
            match = re.fullmatch(rb"([A-Za-z_]+)=(-?[0-9]+)\n", line)
            need(match is not None, "malformed bounded core header")
            need(match[1].decode("ascii") == field, "unexpected core header order")
            fields[field] = int(match[2])
    return fields


def mask_matches(expected, actual):
    return type(expected) is int and 0 <= expected <= 65535 and expected == actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--reference", required=True, action="append", type=Path)
    parser.add_argument("--interpreter", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report_path = args.report.resolve()
    interpreter = args.interpreter.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    need(not any(output.iterdir()), "use a fresh evidence directory")
    work = output / "transient"
    work.mkdir()
    report = json.loads(report_path.read_text())
    need(report["status"] == "passed", "candidate qualification failed")
    need(report["sourceCheckout"] == report["sourceAtEnd"], "candidate sources changed")
    fixtures, cases, checks = (indexed(report[key]) for key in ("fixtures", "runtimeCases", "checks"))
    need(len(fixtures) == 693 and len(cases) == 681, "unexpected candidate fixture count")
    need(all(row["pass"] is True for row in checks.values()), "candidate check failed")
    interpreter_sha = digest(interpreter)
    need(report["tools"][str(interpreter)] == interpreter_sha, "interpreter identity differs")
    references = []
    contracts = []
    core_checks = []
    counts = Counter()
    for path in args.reference:
        path = path.resolve()
        original = json.loads(path.read_text())
        need(original["status"] == "passed", "reference qualification failed")
        old_fixtures = indexed(original["fixtures"])
        old_cases = indexed(original["runtimeCases"])
        need(fixtures == old_fixtures, "source, compact or image identity changed")
        need(report["oracles"] == original["oracles"], "conversion oracle changed")
        need({name: {key: value for key, value in case.items() if key != "expectIgnoreMask"}
              for name, case in cases.items()} == old_cases, "pre-existing runtime contract changed")
        verified = 0
        for fixture in fixtures.values():
            for kind in ("source", "compact", "image"):
                for root in (report_path.parent, path.parent):
                    need(digest(retained(root, fixture[kind])) == fixture[kind + "Sha256"],
                         "retained fixture bytes differ from recorded digest")
                verified += 1
        references.append({"report": str(path), "sha256": digest(path),
                           "matchedFixtures": len(fixtures), "matchedRuntimeContracts": len(cases),
                           "matchedSourceCompactImageHashes": verified,
                           "onlyAddedContractField": "expectIgnoreMask"})

    for name, case in cases.items():
        mask = case.get("expectIgnoreMask")
        need(type(mask) is int and mask in (0, 1024), "missing or invalid CIU ignore-mask expectation")
        source = retained(report_path.parent, fixtures[name]["source"]).read_text()
        assignments = [int(value) for value in re.findall(r"(?m)^ loc (-?[0-9]+)\n sim$", source)]
        need(len(assignments) == len(re.findall(r"(?m)^ sim$", source)), "unrecognized SIM assignment")
        need(mask == (assignments[-1] if assignments else 0), "contract differs from last SIM assignment")
        if "-mask-restored-handler-" in name or "-wrong-handler-trap-" in name:
            need(assignments == [1024, 0] and mask == 0, "handler failed to restore zero mask")
            counts["restoredHandlerContracts"] += 1
        fatal = case["expectStatus"] == 1 and case.get("expectStderrIncludes") in FATAL
        counts["contracts"] += 1
        counts["mask" + str(mask)] += 1
        counts[case["model"] + "Mask" + str(mask)] += 1
        contracts.append({"name": name, "imageSha256": case["imageSha256"],
                          "expectStatus": case["expectStatus"], "expectIgnoreMask": mask,
                          "explicitSimAssignments": assignments, "fatalCoreExpected": fatal})
        if not fatal:
            continue
        core = work / "int.core"
        need(not core.exists(), "stale transient core")
        try:
            result = subprocess.run([str(interpreter), "-n1000000",
                                     str(retained(report_path.parent, case["image"]))],
                                    cwd=work, env=dict(os.environ, TMPDIR=str(work), TMP=str(work)),
                                    capture_output=True, timeout=30)
            need(result.returncode == case["expectStatus"] and result.stdout == b"",
                 "fatal replay exit/stdout mismatch")
            need(case["expectStderrIncludes"].encode() in result.stderr, "fatal diagnostic mismatch")
            need(core.is_file(), "fatal replay did not produce a core")
            fields = read_core_header(core)
            need((fields["wsize"], fields["psize"]) == MODELS[case["model"]], "core model differs")
            need(fields["OnTrap"] == 2, "core fatal-trap state differs")
            need(mask_matches(mask, fields["IgnMask"]), "core ignore mask differs")
            wrong_mask = 0 if mask else 1024
            wrong_mask_rejected = not mask_matches(wrong_mask, fields["IgnMask"])
            need(wrong_mask_rejected, "wrong-mask control accepted")
            core_checks.append({"name": name, "model": case["model"],
                                "imageSha256": case["imageSha256"],
                                "status": result.returncode, "diagnostic": case["expectStderrIncludes"],
                                "expectedIgnoreMask": mask, "observedIgnoreMask": fields["IgnMask"],
                                "wrongExpectedIgnoreMask": wrong_mask,
                                "wrongMaskRejected": wrong_mask_rejected,
                                "coreByteLength": core.stat().st_size, "coreSha256": digest(core)})
            counts["fatalMask" + str(mask)] += 1
        finally:
            core.unlink(missing_ok=True)
            (work / "int.mess").unlink(missing_ok=True)
    need(counts["fatalMask1024"] == 27 and counts["mask1024"] == 54, "masked case count changed")
    need(counts["restoredHandlerContracts"] == 12, "handler case count changed")
    invalid_masks = (True, False, -1, 65536, 0.0, "0", None)
    need(all(not mask_matches(value, 0) for value in invalid_masks), "invalid mask contract accepted")
    need(mask_matches(0, 0) and mask_matches(1024, 1024) and mask_matches(65535, 65535),
         "valid mask contract rejected")
    need(not list(output.rglob("int.core")), "native core bytes retained")
    need(not any(work.iterdir()), "unexpected transient runtime output retained")
    work.rmdir()
    need(digest(interpreter) == interpreter_sha, "interpreter changed during replay")
    result = {"schemaVersion": 1, "status": "passed", "report": str(report_path),
              "reportSha256": digest(report_path), "source": report["sourceCheckout"],
              "interpreter": str(interpreter), "interpreterSha256": interpreter_sha,
              "references": references, "counts": dict(counts), "contracts": contracts,
              "nativeFatalCoreChecks": core_checks,
              "invalidMaskContractRejections": len(invalid_masks),
              "validMaskContractControls": 3, "wrongMaskRejections": len(core_checks),
              "retainedNativeCoreFiles": 0,
              "scope": "Independent native mask-contract audit, fixture-byte identity comparison, "
                       "and bounded transient fatal-core header checks; public Wasm qualification remains separate."}
    (output / "mask-contract-audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("source", "contracts", "nativeFatalCoreChecks")}, indent=2))


if __name__ == "__main__":
    main()
