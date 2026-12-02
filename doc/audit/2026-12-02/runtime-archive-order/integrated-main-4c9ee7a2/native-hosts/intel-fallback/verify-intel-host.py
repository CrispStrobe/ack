#!/usr/bin/env python3
"""Bind the completed isolated CI job to the retained exact-source/Intel receipt."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
import zipfile


SOURCE = "4c9ee7a2d19df66f12568a034bdc3f3c14e91806"
SOURCE_TREE = "e27db8a8af3c55047fb039f924e5cc19737e8903"
HEAD = "6df1088d7a900462bd31a48e5c67f5a37b7d962b"
WORKFLOW_TREE = "afaec9933a4232f516fcd7e1b1d600913d4cf152"
BRANCH = "ci/macos-intel-4c9ee7a2-20261202"
WORKFLOW = "ACK Intel macOS qualification (4c9ee7a2)"
RUN = 46979284131
JOB = 143815472278
CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
EXPECTED_STEPS = [
    "Set up job", "Run " + CHECKOUT,
    "Verify and record clean pinned source and Intel macOS host",
    "brew", "Python build dependencies", "Check reproducible MIPS assembler tables",
    "Preserve MIPS table reproducibility controls", "make",
    "Preserve optimizer binary-output regression", "Preserve EM library reproducibility controls",
    "Preserve pinned source and Intel host receipt", "Post Run " + CHECKOUT, "Complete job",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--jobs", type=Path, required=True)
    parser.add_argument("--head-runs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run = json.loads(args.run.read_bytes())
    jobs = json.loads(args.jobs.read_bytes())
    head_runs = json.loads(args.head_runs.read_bytes())
    metadata = json.loads(args.metadata.read_bytes())
    require(run["id"] == RUN and run["head_sha"] == HEAD, "run identity mismatch")
    require(run["event"] == "push" and run["head_branch"] == BRANCH, "trigger identity mismatch")
    require(run["name"] == WORKFLOW and run["path"] == ".github/workflows/ccpp.yml", "workflow identity mismatch")
    require(run["head_commit"]["tree_id"] == WORKFLOW_TREE and run["run_attempt"] == 1, "workflow tree or attempt mismatch")
    require(run["status"] == "completed" and run["conclusion"] == "success", "workflow did not succeed")
    require(head_runs["total_count"] == 1 and [row["id"] for row in head_runs["workflow_runs"]] == [RUN], "another workflow ran at this exact head")
    require(jobs["total_count"] == 1 and len(jobs["jobs"]) == 1, "unexpected job inventory")
    job = jobs["jobs"][0]
    require(job["id"] == JOB and job["run_id"] == RUN and job["head_sha"] == HEAD, "job identity mismatch")
    require(job["name"] == "build-macos", "unexpected job")
    require(job["status"] == "completed" and job["conclusion"] == "success", "job did not succeed")
    require(job["labels"] == ["macos-15-intel"] and job["runner_id"] != 0, "Intel runner was not assigned")
    require([step["name"] for step in job["steps"]] == EXPECTED_STEPS, "step inventory/order mismatch")
    require(all(step["status"] == "completed" and step["conclusion"] == "success" for step in job["steps"]), "at least one step did not succeed")
    artifact_name = f"ack-intel-macos-source-host-4c9ee7a2-{RUN}-1"
    matches = [item for item in metadata["artifacts"] if item["name"] == artifact_name]
    require(len(matches) == 1, "host receipt artifact missing or duplicated")
    artifact = matches[0]
    require(artifact["workflow_run"]["id"] == RUN and artifact["workflow_run"]["head_sha"] == HEAD, "artifact provenance mismatch")
    data = args.zip.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == artifact["size_in_bytes"] and "sha256:" + digest == artifact["digest"], "host artifact bytes mismatch")
    with zipfile.ZipFile(args.zip) as z:
        infos = z.infolist()
        require(len(infos) == 1 and infos[0].filename == "source-host.json", "unexpected host artifact membership")
        require(stat.S_IFMT(infos[0].external_attr >> 16) in (0, stat.S_IFREG), "host receipt is nonregular")
        receipt_bytes = z.read(infos[0])
    receipt = json.loads(receipt_bytes)
    require(receipt["schema_version"] == 1 and receipt["passed"] is True and receipt["failures"] == [], "host guard did not pass")
    require(receipt["scope"] == "Intel macOS only; no arm64 qualification", "scope mismatch")
    require(receipt["expected_source"] == {"commit": SOURCE, "tree": SOURCE_TREE}, "compiled source expectation mismatch")
    checks = receipt["source_and_host_commands"]
    expected = {
        "commit": (["git", "rev-parse", "HEAD"], SOURCE),
        "tree": (["git", "rev-parse", "HEAD^{tree}"], SOURCE_TREE),
        "status_including_ignored": (["git", "status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching"], ""),
        "uname_system": (["uname", "-s"], "Darwin"),
        "uname_machine": (["uname", "-m"], "x86_64"),
    }
    for key, (command, stdout) in expected.items():
        require(checks[key]["command"] == command and checks[key]["exit_code"] == 0 and checks[key]["stdout"] == stdout, key + " failed")
    require(checks["sw_vers"]["command"] == ["sw_vers"] and checks["sw_vers"]["exit_code"] == 0, "macOS version command failed")
    version = dict(re.findall(r"^([^:]+):\s*(.+)$", checks["sw_vers"]["stdout"], re.M))
    require(version.get("ProductName") == "macOS" and version.get("ProductVersion", "").startswith("15."), "unexpected macOS product/version")
    require(receipt["python_host"]["system"] == "Darwin" and receipt["python_host"]["machine"] == "x86_64", "Python platform mismatch")
    for key in ("arm64_capable", "rosetta_translated"):
        require(checks[key]["stdout"] != "1", "Apple Silicon or Rosetta indicated")
    expected_ci = {
        "GITHUB_REPOSITORY": "CrispStrobe/ack", "GITHUB_WORKFLOW": WORKFLOW,
        "GITHUB_WORKFLOW_REF": "CrispStrobe/ack/.github/workflows/ccpp.yml@refs/heads/" + BRANCH,
        "GITHUB_WORKFLOW_SHA": HEAD, "GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/heads/" + BRANCH,
        "GITHUB_SHA": HEAD, "GITHUB_RUN_ID": str(RUN), "GITHUB_RUN_ATTEMPT": "1", "GITHUB_JOB": "build-macos",
        "RUNNER_OS": "macOS", "RUNNER_ARCH": "X64", "RUNNER_NAME": job["runner_name"],
    }
    for key, value in expected_ci.items():
        require(receipt["ci"].get(key) == value, "receipt CI binding mismatch: " + key)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "source-host.json").write_bytes(receipt_bytes)
    target = args.output / "source-host-artifact.zip"
    if args.zip.resolve() != target.resolve():
        shutil.copyfile(args.zip, target)
    result = {
        "scope": "Successful Intel macOS qualification of exact original main source; no arm64 qualification",
        "workflow_head": HEAD, "workflow_tree": WORKFLOW_TREE,
        "compiled_source_commit": SOURCE, "compiled_source_tree": SOURCE_TREE,
        "run_id": RUN, "job_id": JOB, "run_attempt": 1,
        "only_one_workflow_at_exact_head": True, "only_one_job": True,
        "artifact_id": artifact["id"], "artifact_bytes": len(data), "artifact_sha256": digest,
        "receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        "macos": version, "machine": "x86_64", "python_host": receipt["python_host"],
        "runner": {key: job[key] for key in ("runner_id", "runner_name", "labels")},
        "runner_image": {key: receipt["ci"].get(key) for key in ("ImageOS", "ImageVersion")},
        "all_original_steps_successful": True, "all_steps": job["steps"],
        "outer_timestamps": {"created_at": run["created_at"], "run_started_at": run["run_started_at"],
                             "job_started_at": job["started_at"], "job_completed_at": job["completed_at"]},
        "receipt_recorded_utc": receipt["recorded_utc"],
        "timestamp_note": "Raw API and runner timestamps are retained as supplied; no clock-synchronization or elapsed-time inference is required.",
        "passed": True,
    }
    (args.output / "host-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("run_id", "job_id", "artifact_id", "macos", "machine", "passed")}, indent=2))


if __name__ == "__main__":
    main()
