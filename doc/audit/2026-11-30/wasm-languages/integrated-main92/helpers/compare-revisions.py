#!/usr/bin/env python3
"""Compare independently qualified packages from two explicit source revisions.

Each package is validated against its own clean immutable source first. Only
then are distributed assets and decoded payloads compared. This does not change
the same-revision comparator or imply identical full ZIPs/source trees.
"""
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parent
REFERENCE_REVISION = "bf7e6db1a4ebab67bbb30ba2effad095098b6c16"
CANDIDATE_REVISION = "92e02dc9ebf543ce99da16be6b301eb18b668cb1"

spec = importlib.util.spec_from_file_location("package_comparison", BASE / "compare-final-packages.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


def main():
    inputs = {
        "reference": (BASE / "remote-ci-final", REFERENCE_REVISION),
        "candidate": (HERE, CANDIDATE_REVISION),
    }
    packages = {}
    report = {"schemaVersion": 1, "comparisonKind": "cross-revision",
              "zipReproducibilityClaimed": False,
              "scope": "Exact distributed assets and decoded target payloads after separate validation of each package's own source revision.",
              "errors": []}
    baseline = json.loads((BASE / "remote-ci-final/verification.json").read_text())
    helper.require(baseline["status"] == "passed" and baseline["source"]["revision"] == REFERENCE_REVISION,
                   "reference qualification is absent or mismatched")
    report["referenceQualification"] = helper.file_identity(BASE / "remote-ci-final/verification.json")
    for label, (root, revision) in inputs.items():
        package = helper.load_package(root / "inner-extracted", revision)
        packages[label] = package
        receipt_path = root / "artifact/wasm/build-receipt.json"
        receipt = helper.read_receipt(receipt_path, package)
        archive = helper.file_identity(root / "artifact/wasm/ack-wasm-cpm.zip")
        helper.require(receipt["archive"]["sha256"] == archive["sha256"]
                       and receipt["archive"]["bytes"] == archive["bytes"], "inner ZIP differs from its build receipt")
        report[label] = {"directory": package["directory"], "source": package["manifest"]["source"],
                         "manifestSha256": helper.digest(package["manifestBytes"]),
                         "buildReceipt": helper.file_identity(receipt_path), "zipIdentityOnly": archive,
                         "toolchain": package["manifest"]["toolchain"], "native": package["manifest"]["native"]}
    a, b = packages["reference"], packages["candidate"]
    report["distribution"] = helper.compare_contents(a["assets"], b["assets"])
    report["targetPayload"] = helper.compare_contents(a["payload"], b["payload"])
    changes = []
    for path, old, new in helper.differences(a["manifest"], b["manifest"]):
        source_change = len(path) == 2 and path[0] == "source" and path[1] in (
            "revision", "sourceTreeSha256", "sourceFileCount")
        if source_change:
            allowed, reason = True, "Intentional difference between two separately validated clean source revisions."
        else:
            allowed, reason = helper.classify_manifest_difference(path, a, b)
        changes.append({"path": list(path), "reference": old, "candidate": new,
                        "allowedDifference": allowed, "intentionalSourceChange": source_change, "reason": reason})
    report["manifest"] = {"bytesIdentical": a["manifestBytes"] == b["manifestBytes"],
                          "allDifferencesAttributed": all(d["allowedDifference"] for d in changes),
                          "differences": changes}
    if not report["distribution"]["allBytesIdentical"]:
        report["errors"].append("Non-manifest distribution files differ.")
    if not report["targetPayload"]["allBytesIdentical"]:
        report["errors"].append("Decoded target payload files differ.")
    if not report["manifest"]["allDifferencesAttributed"]:
        report["errors"].append("Unattributed manifest difference.")
    report["passed"] = not report["errors"]
    destination = HERE / "cross-revision-comparison.json"
    destination.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "referenceRevision": REFERENCE_REVISION,
                      "candidateRevision": CANDIDATE_REVISION,
                      "distributionIdentical": report["distribution"]["identicalCount"],
                      "targetPayloadIdentical": report["targetPayload"]["identicalCount"],
                      "manifestDifferenceCount": len(changes), "errors": report["errors"],
                      "report": str(destination)}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
