#!/usr/bin/env python3
"""Bind the fifteen reported public gates to source and retain original metadata.

This verifies GitHub step outcomes only. It never substitutes for downloading
the original public package, per-engine reports or returned core bytes.
Run from the ACK repository root; the native verifier must be adjacent.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import runpy

HEAD = "5438a910a1ca77b0804aff93deb82351a95cc7e6"
TREE = "0b593fd567e4838c912b55fb74fe3bb1d698533d"
BASE = "55ffff4382fd360ffcb7671588a6c13824911fa1"
CHECKOUT = "11b85a9e9ca101764b24e9c26758e5431453287d"
INVENTORY = "4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03"
NATIVE = Path(__file__).with_name("verify-em-float-int-native.py")
native = runpy.run_path(str(NATIVE))
require, git, sha, digest = (native[k] for k in ("require", "git", "sha", "digest"))


def verify(meta):
    run, job, pr = (meta[k] for k in ("run", "job", "pullRequest"))
    require(meta["head"] == HEAD and meta["tree"] == TREE and
            meta["expectedCheckout"] == CHECKOUT and meta["runId"] == 49227404325,
            "metadata source identity")
    require(run["id"] == meta["runId"] == job["run_id"] and job["id"] == 151442999438
            and run["head_sha"] == HEAD and run["head_commit"]["id"] == HEAD
            and run["head_commit"]["tree_id"] == TREE
            and run["event"] == "pull_request" and run["path"] == ".github/workflows/wasm.yml"
            and run["name"] == "Wasm hosted compiler" and job["name"] == "multi-language-cpm",
            "workflow, job or source binding")
    require(run["repository"]["id"] == run["head_repository"]["id"] == 1476300213
            and pr["number"] == 371 and pr["head"]["sha"] == HEAD
            and pr["head"]["ref"] == run["head_branch"] and pr["base"]["ref"] == "main"
            and all(pr[k]["repo"]["id"] == 1476300213 and
                    pr[k]["repo"]["full_name"] == "CrispStrobe/ack" for k in ("head", "base")),
            "repository or PR binding")
    if run["pull_requests"]:
        require(any(p["number"] == 371 and p["head"]["sha"] == HEAD
                    for p in run["pull_requests"]), "conflicting run PR association")
    require(native["tree"](HEAD) == native["tree"](CHECKOUT) == TREE, "complete source trees")
    parents = [line[7:] for line in git("cat-file", "commit", CHECKOUT).decode().splitlines()
               if line.startswith("parent ")]
    require(parents == [BASE, HEAD], "expected synthetic checkout parents")
    inventory, count = native["inventory"](HEAD)
    require(inventory == INVENTORY, "source inventory")
    workflow_bytes = git("show", HEAD + ":.github/workflows/wasm.yml")
    names = [part.splitlines()[0] for part in workflow_bytes.decode().split("      - name: ")[1:]
             if "scripts/test-wasm-em64.py" in part]
    require(len(names) == len(set(names)) == 15, "required gate inventory")
    steps = []
    for name in names:
        matches = [s for s in job["steps"] if s["name"] == name]
        require(len(matches) == 1 and matches[0]["status"] == "completed"
                and matches[0]["conclusion"] == "success", "gate not successful: " + name)
        steps.append(matches[0])
    return dict(schemaVersion=1, status="passed", capturedUtc=meta["capturedUtc"],
                repository="CrispStrobe/ack", pullRequest=371, head=HEAD, tree=TREE,
                expectedCheckout=CHECKOUT, sourceInventorySha256=inventory, sourceFiles=count,
                expectedCheckoutEvidence="Git tree and parent-set binding to the known PR merge ref; "
                                         "the original public artifact must confirm its actual checkout.",
                sourceWorkflowSha256=sha(workflow_bytes),
                run={k: run[k] for k in ("id", "name", "status", "conclusion", "run_number",
                                         "jobs_url", "logs_url", "workflow_id", "html_url")},
                jobId=job["id"], jobStatus=job["status"], jobConclusion=job["conclusion"],
                requiredStepCount=15, requiredSteps=steps,
                originalPublicArtifactAudit=dict(status="pending",
                    reason="Original package, per-engine reports and returned core bytes have not "
                           "been downloaded and independently audited by this gate check."),
                scope="All fifteen required exact64 Node and three-browser workflow steps are "
                      "reported successful for the reviewed source. The broader workflow outcome "
                      "and independent original-artifact audit remain separate.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    original = args.metadata.read_bytes()
    meta = json.loads(original)
    receipt = verify(meta)
    args.output.mkdir(parents=True, exist_ok=True)
    compressed = gzip.compress(original, mtime=0)
    filename = "em-float-int-public-gate-metadata.json.gz"
    (args.output / filename).write_bytes(compressed)
    receipt["originalMetadata"] = dict(filename=filename, sha256=sha(compressed),
                                       bytes=len(compressed), uncompressedSha256=sha(original),
                                       uncompressedBytes=len(original),
                                       description="Complete original workflow-run, job and PR objects; "
                                                   "original artifact-list snapshot is also retained.")
    receipt["verifierSha256"] = {p.name: sha(p.read_bytes()) for p in (Path(__file__), NATIVE)}
    (args.output / "em-float-int-public-gates.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: receipt[k] for k in ("status", "head", "tree", "requiredStepCount",
                                             "run", "jobId", "jobStatus", "jobConclusion")}, indent=2))


if __name__ == "__main__":
    main()
