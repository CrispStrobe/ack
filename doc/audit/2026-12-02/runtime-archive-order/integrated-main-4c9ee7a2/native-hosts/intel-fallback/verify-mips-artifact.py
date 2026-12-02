#!/usr/bin/env python3
"""Verify retained Intel Mac MIPS bytes against GitHub metadata and pinned Git."""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import zipfile


SOURCE = "4c9ee7a2d19df66f12568a034bdc3f3c14e91806"
TREE = "e27db8a8af3c55047fb039f924e5cc19737e8903"
WORKFLOW_HEAD = "6df1088d7a900462bd31a48e5c67f5a37b7d962b"
RUN = 46979284131
ARTIFACT = 15658571029
MODES = ("native-1", "native-2", "native-3", "ascending", "descending", "rotated")
OUTPUTS = ("definitions.y", "tokens.y", "rules.y")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    def git(path):
        return subprocess.check_output(["git", "show", SOURCE + ":" + path], cwd=args.repo,
                                       env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})

    metadata = json.loads(args.metadata.read_bytes())
    archive = args.zip.read_bytes()
    require(metadata["id"] == ARTIFACT, "artifact identity mismatch")
    require(metadata["workflow_run"]["id"] == RUN, "run identity mismatch")
    require(metadata["workflow_run"]["head_sha"] == WORKFLOW_HEAD, "workflow head mismatch")
    require(metadata["name"] == "ack-mips-tables-macos-" + WORKFLOW_HEAD, "artifact name mismatch")
    require(len(archive) == metadata["size_in_bytes"], "artifact size mismatch")
    require("sha256:" + sha(archive) == metadata["digest"], "artifact digest mismatch")

    with zipfile.ZipFile(args.zip) as z:
        infos = z.infolist()
        require(len({entry.filename for entry in infos}) == len(infos), "duplicate member")
        require(all(stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG) for entry in infos), "nonregular member")
        files = {entry.filename: z.read(entry) for entry in infos}
    expected = {"qualification.json", "generator.lua", "ordered-pairs.lua"}
    for fixture in ("small", "mips32"):
        expected.add(fixture + "/instructions.dat")
        for mode in MODES:
            expected.update(f"{fixture}/{mode}/{name}" for name in (*OUTPUTS, "stdout.log", "stderr.log"))
    require(set(files) == expected, "incomplete or unexpected ZIP membership")
    report = json.loads(files["qualification.json"])
    require(report["schemaVersion"] == 1, "schema mismatch")
    require(report["sourceRevision"] == SOURCE and report["sourceTree"] == TREE, "compiled source identity mismatch")
    require(report["sourceDirty"] is False, "source was dirty")
    require(report["passed"] is True and report["summary"] == {"controls": 12, "passed": 12, "failed": 0}, "MIPS controls did not all pass")
    require(set(report["fixtures"]) == {"small", "mips32"}, "fixture inventory mismatch")
    harness = git("scripts/test-mips-table-reproducibility.py")
    require(sha(harness) == report["harnessSha256"], "source harness hash mismatch")
    constants = {}
    for node in ast.parse(harness).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ("WRAPPER", "SMALL_INPUT", "SMALL_EXPECTED"):
                constants[node.targets[0].id] = ast.literal_eval(node.value)
    require(files["ordered-pairs.lua"] == constants["WRAPPER"].encode("ascii"), "wrapper bytes differ from pinned harness")
    require(sha(files["ordered-pairs.lua"]) == report["wrapperSha256"], "wrapper receipt hash mismatch")
    require(files["generator.lua"] == git("mach/mips/as/mktables.lua"), "generator differs from pinned source")
    require(sha(files["generator.lua"]) == report["generator"]["sha256"], "generator receipt hash mismatch")
    require(files["small/instructions.dat"] == constants["SMALL_INPUT"], "small input differs from pinned fixture")
    require(files["mips32/instructions.dat"] == git("mach/mips/as/instructions.dat"), "MIPS input differs from pinned source")
    rows = []
    for fixture, value in report["fixtures"].items():
        require(value["passed"] is True, "fixture did not pass")
        require(sha(files[fixture + "/instructions.dat"]) == value["inputSha256"], "fixture input hash mismatch")
        require([row["mode"] for row in value["cases"]] == list(MODES), "case inventory/order mismatch")
        for row in value["cases"]:
            mode = row["mode"]
            prefix = f"{fixture}/{mode}/"
            require(row["passed"] is True and row["errors"] == [] and row["exitCode"] == 0, "case failed")
            require(set(row["files"]) == set(OUTPUTS), "output inventory mismatch")
            for name in OUTPUTS:
                content = files[prefix + name]
                require(row["files"][name] == {"bytes": len(content), "sha256": sha(content)}, "output receipt mismatch")
                require(content == files[f"{fixture}/native-1/{name}"], "output changes across traversal modes")
                if fixture == "small":
                    require(content == constants["SMALL_EXPECTED"][name], "small output differs from independent exact fixture")
            for stream in ("stdout", "stderr"):
                require(sha(files[prefix + stream + ".log"]) == row[stream + "Sha256"], "stream receipt mismatch")
            if not mode.startswith("native-"):
                traversals = [line.split("\t")[1:] for line in files[prefix + "stderr.log"].decode("ascii").splitlines() if line.startswith("MIPS_PAIRS\t")]
                require(len(traversals) == row["controlledTraversals"] and len(traversals) > 0, "missing controlled traversal")
                for words in traversals:
                    ordered = sorted(words)
                    expected_order = ordered[::-1] if mode == "descending" else ordered[1:] + ordered[:1] if mode == "rotated" else ordered
                    require(words == expected_order, "traversal order mismatch")
                    require(sha("\n".join(words).encode("ascii")) == row["traversalSha256"], "traversal receipt hash mismatch")
            rows.append({"fixture": fixture, "mode": mode, "passed": True})
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "mips-source-receipt.json").write_bytes(files["qualification.json"])
    destination = args.output / "mips-artifact.zip"
    if args.zip.resolve() != destination.resolve():
        shutil.copyfile(args.zip, destination)
    result = {
        "scope": "Retained generated-table artifact byte/source audit; CI execution is established separately by the job metadata",
        "artifact_id": ARTIFACT, "run_id": RUN, "workflow_head": WORKFLOW_HEAD,
        "compiled_source_commit": SOURCE, "compiled_source_tree": TREE,
        "archive_bytes": len(archive), "archive_sha256": sha(archive), "member_count": len(files),
        "members": [{"path": name, "bytes": len(content), "sha256": sha(content)} for name, content in sorted(files.items())],
        "harness_sha256": sha(harness), "generator_sha256": sha(files["generator.lua"]),
        "all_receipted_file_sizes_and_hashes_verified": True,
        "complete_exact_member_inventory_verified": True,
        "generated_outputs_equal_across_all_six_modes": True,
        "small_outputs_match_pinned_independent_fixture": True,
        "controlled_traversal_logs_match_receipts_and_order": True,
        "controls": rows, "passed": True,
    }
    (args.output / "mips-artifact-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("artifact_id", "archive_bytes", "archive_sha256", "member_count", "passed")}, indent=2))


if __name__ == "__main__":
    main()
