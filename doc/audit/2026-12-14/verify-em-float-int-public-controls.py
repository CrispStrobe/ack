#!/usr/bin/env python3
"""Check retained CFI/CFU public evidence and reject altered provenance/results.

Run from the ACK repository root. No package is downloaded or fixture executed.
Only copies in temporary directories are changed; the original API objects and
the retained receipt/ledger stay untouched. Recomputed ledger hashes in result
controls exercise semantic checks rather than just the outer digest check.
"""
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import tempfile


HERE = Path(__file__).resolve().parent
VERIFIER = HERE / "verify-em-float-int-public.py"
METADATA = HERE / "em-float-int-public-metadata.json.gz"
RECEIPT = "em-float-int-public.json"
LEDGER = "em-float-int-public-ledger.json.gz"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    current = runpy.run_path(str(VERIFIER))
    verify, retained, require = (current[name] for name in (
        "verify_origin_metadata", "verify_retained", "require"))
    meta = json.loads(gzip.decompress(METADATA.read_bytes()))
    original = json.loads((HERE / RECEIPT).read_bytes())
    safe = json.loads(gzip.decompress((HERE / LEDGER).read_bytes()))
    gate_path = HERE / "em-float-int-public-gates.json"
    gates = json.loads(gate_path.read_bytes())
    require(meta == safe["originalMetadata"], "retained API objects differ")
    origin = verify(meta)
    positive = retained(HERE)
    steps = {step["name"]: step for step in meta["job"]["steps"]}
    require(gates["head"] == meta["head"] and gates["run"]["id"] == meta["runId"] and
            gates["jobId"] == meta["job"]["id"] and
            gates["requiredStepCount"] == len(gates["requiredSteps"]) == 15 and
            all(steps[step["name"]] == step for step in gates["requiredSteps"]),
            "final job differs from the original required-step receipt")
    require(meta["run"]["pull_requests"] == [] and
            origin["pullRequestBinding"]["kind"] == "separate-merged-pull-request",
            "actual separate PR association not checked")

    mutations = [
        ("missing-separate-pr", ("pullRequest",), None),
        ("wrong-pr-number", ("pullRequest", "number"), 372),
        ("wrong-pr-url", ("pullRequest", "url"),
         "https://api.github.com/repos/CrispStrobe/ack/pulls/372"),
        ("wrong-pr-head", ("pullRequest", "head", "sha"), meta["checkout"]),
        ("wrong-head-repository", ("pullRequest", "head", "repo", "id"), 1476300214),
        ("wrong-base-repository", ("pullRequest", "base", "repo", "id"), 1476300214),
        ("wrong-source-branch", ("pullRequest", "head", "ref"), "main"),
        ("wrong-base-branch", ("pullRequest", "base", "ref"), "different-base"),
        ("wrong-base-parent", ("pullRequest", "base", "sha"), meta["head"]),
        ("unmerged-pr", ("pullRequest", "merged"), False),
        ("wrong-merge-parents", ("pullRequest", "merge_commit_sha"), meta["head"]),
        ("conflicting-run-association", ("run", "pull_requests"),
         [{"number": 372, "head": {"sha": meta["head"]}}]),
        ("wrong-artifact-run", ("artifact", "workflow_run", "id"), meta["runId"] + 1),
        ("wrong-artifact-checkout", ("artifact", "name"), "ack-wasm-targets-" + meta["head"]),
    ]
    controls = []

    def rejected(name, operation):
        try:
            operation()
        except ValueError as exc:
            controls.append(dict(name=name, status="rejected-as-required", error=str(exc)))
        else:
            raise ValueError("accepted mutated evidence: " + name)

    for name, path, value in mutations:
        altered = deepcopy(meta)
        slot = altered
        for key in path[:-1]:
            slot = slot[key]
        slot[path[-1]] = value
        rejected(name, lambda: verify(altered))

    altered = deepcopy(meta)
    gate = next(step for step in altered["job"]["steps"]
                if step["name"] == "Execute CFI and CFU exact integer results in Node and three browsers")
    gate["conclusion"] = "failure"
    rejected("failed-required-cfi-cfu-gate", lambda: verify(altered))

    node = safe["engines"]["node"]
    executed = next(name for name, row in node.items() if "exitCode" in row)
    refused = next(name for name, row in node.items() if "refusal" in row)
    core = next(name for name, row in node.items() if "ignoreMask" in row)
    stacked = next(name for name, row in node.items() if "stackBytes" in row)
    fra = next(name for name, row in node.items() if "fraDefined" in row)
    floating = next(name for name, row in node.items() if "floatWarning" in row)
    result_mutations = [
        ("wrong-runtime-status", executed, "exitCode", node[executed]["exitCode"] + 1),
        ("wrong-em24-refusal", refused, "refusal", "EXECUTED"),
        ("wrong-ignore-mask", core, "ignoreMask", node[core]["ignoreMask"] ^ 1024),
        ("wrong-stack-depth", stacked, "stackBytes", node[stacked]["stackBytes"] + 1),
        ("wrong-fra-state", fra, "fraDefined", not node[fra]["fraDefined"]),
        ("wrong-float-warning", floating, "floatWarning", not node[floating]["floatWarning"]),
        ("unexpected-core-body-field", core, "coreHex", "00"),
    ]
    with tempfile.TemporaryDirectory(prefix="ack-cfi-public-controls-") as temporary:
        folder = Path(temporary)
        for name, label, key, value in result_mutations:
            changed, receipt = deepcopy(safe), deepcopy(original)
            changed["engines"]["node"][label][key] = value
            data = gzip.compress(json.dumps(changed, sort_keys=True,
                                           separators=(",", ":")).encode(), mtime=0)
            (folder / LEDGER).write_bytes(data)
            receipt["ledgerSha256"] = sha(data)
            (folder / RECEIPT).write_text(json.dumps(receipt, indent=2) + "\n")
            rejected(name, lambda: retained(folder))

    result = dict(
        schemaVersion=1, status="passed", head=meta["head"], checkout=meta["checkout"],
        runId=meta["runId"], artifactId=meta["artifact"]["id"],
        metadataSha256=sha(METADATA.read_bytes()), verifierSha256=sha(VERIFIER.read_bytes()),
        receiptSha256=sha((HERE / RECEIPT).read_bytes()), ledgerSha256=sha((HERE / LEDGER).read_bytes()),
        originalGateReceiptSha256=sha(gate_path.read_bytes()), originalGateStepObjectsMatching=15,
        positiveBinding=origin["pullRequestBinding"], positiveRetainedStatus=positive["status"],
        negativeControls=controls,
        scope="Original GitHub metadata and safe ledger verified unchanged. Synthetic copies exercise "
              "15 provenance/required-gate refusals and seven result/schema refusals. Original ZIP, "
              "package files, raw diagnostics and core bodies are not reread or retained here.")
    (HERE / "em-float-int-public-controls.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
