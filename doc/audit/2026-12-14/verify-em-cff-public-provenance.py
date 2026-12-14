#!/usr/bin/env python3
"""Replay the original CFF provenance failure and reject mismatched PR evidence.

Run from the ACK repository root. Read only the retained original API metadata
and Git objects; do not download packages, execute fixtures or read core bodies.
"""
import ast
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import subprocess


HERE = Path(__file__).resolve().parent
VERIFIER = HERE / "verify-em-cff-public.py"
METADATA = HERE / "em-cff-public-metadata.json.gz"
ORIGINAL = "022249aa17c9691fcf70540f465122c5e3ad2e1b"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    current = runpy.run_path(str(VERIFIER))
    verify, require = current["verify_origin_metadata"], current["require"]
    meta = json.loads(gzip.decompress(METADATA.read_bytes()))
    require(meta["run"]["pull_requests"] == [], "original association changed")
    origin = verify(meta)
    require(origin["pullRequestBinding"]["kind"] == "separate-merged-pull-request",
            "separate PR evidence was not checked")
    old = subprocess.check_output([
        "git", "show", ORIGINAL + ":doc/audit/2026-12-14/verify-em-cff-public.py"])
    original_function = next(n for n in ast.parse(old).body
                             if isinstance(n, ast.FunctionDef) and n.name == "verify_origin_metadata")
    legacy = dict(current)
    exec(compile(ast.Module(body=[original_function], type_ignores=[]),
                 "original-verify-em-cff-public.py", "exec"), legacy)
    try:
        legacy["verify_origin_metadata"](meta)
    except ValueError as exc:
        original_error = str(exc)
    else:
        raise ValueError("original provenance failure no longer reproduced")
    require(original_error == "repository or PR source binding", original_error)

    mutations = [
        ("missing-separate-pr", ("pullRequest",), None),
        ("wrong-pr-number", ("pullRequest", "number"), 369),
        ("wrong-pr-url", ("pullRequest", "url"),
         "https://api.github.com/repos/CrispStrobe/ack/pulls/369"),
        ("wrong-pr-head", ("pullRequest", "head", "sha"), meta["checkout"]),
        ("wrong-head-repository", ("pullRequest", "head", "repo", "id"), 1476300214),
        ("wrong-base-repository", ("pullRequest", "base", "repo", "id"), 1476300214),
        ("wrong-source-branch", ("pullRequest", "head", "ref"), "main"),
        ("wrong-base-branch", ("pullRequest", "base", "ref"), "different-base"),
        ("wrong-base-parent", ("pullRequest", "base", "sha"), meta["head"]),
        ("unmerged-pr", ("pullRequest", "merged"), False),
        ("wrong-merge-parents", ("pullRequest", "merge_commit_sha"), meta["head"]),
        ("conflicting-run-association", ("run", "pull_requests"),
         [{"number": 369, "head": {"sha": meta["head"]}}]),
    ]
    controls = []
    for name, path, value in mutations:
        altered = deepcopy(meta)
        slot = altered
        for key in path[:-1]:
            slot = slot[key]
        slot[path[-1]] = value
        try:
            verify(altered)
        except ValueError as exc:
            controls.append(dict(name=name, status="rejected-as-required", error=str(exc)))
        else:
            raise ValueError("accepted mutated provenance: " + name)
    result = dict(
        schemaVersion=1, status="passed", head=meta["head"], checkout=meta["checkout"],
        runId=meta["runId"], artifactId=meta["artifact"]["id"],
        originalRunPullRequests=[], originalVerifierRevision=ORIGINAL,
        originalVerifierSha256=sha(old), originalError=original_error,
        metadataSha256=sha(METADATA.read_bytes()), verifierSha256=sha(VERIFIER.read_bytes()),
        positiveBinding=origin["pullRequestBinding"], negativeControls=controls,
        scope="Original GitHub API objects are unchanged. The additional merged PR object, "
              "reviewed head, both repository IDs and both Git parent sets supply the missing "
              "association. Synthetic metadata mutations test provenance refusals only.")
    output = HERE / "em-cff-public-provenance.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
