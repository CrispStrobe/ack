#!/usr/bin/env python3
"""Verify retained native W64 frontend evidence; does not execute compilers."""
import argparse
import collections
import datetime
import hashlib
import json
import pathlib
import subprocess
import zipfile

p = argparse.ArgumentParser()
p.add_argument("archive", type=pathlib.Path)
p.add_argument("metadata", type=pathlib.Path)
p.add_argument("output", type=pathlib.Path)
p.add_argument("--job-id", type=int, required=True)
p.add_argument("--job-name", required=True)
p.add_argument("--head", required=True)
p.add_argument("--tree", required=True)
p.add_argument("--repo", default="/tmp/ack-w64-963865bfbe75")
a = p.parse_args()
sha = lambda b: hashlib.sha256(b).hexdigest()
meta = json.loads(a.metadata.read_text())
raw = a.archive.read_bytes()
digest = sha(raw)
assert digest == meta["digest"].removeprefix("sha256:"), "ZIP digest mismatch"
assert len(raw) == meta["size_in_bytes"], "ZIP length mismatch"
git_tree = subprocess.check_output(
    ["git", "-C", a.repo, "rev-parse", a.head + "^{tree}"], text=True).strip()
assert git_tree == a.tree, "Independent Git source-tree mismatch"
counts = collections.Counter()
host_fields = []

def git_bytes(path):
    return subprocess.check_output(["git", "-C", a.repo, "show", a.head + ":" + path])

def collect_host_fields(value, path):
    if isinstance(value, dict):
        for key, child in value.items():
            at = path + "/" + key
            if key.lower() in {"host_os", "host_arch", "host_architecture", "host_machine"}:
                host_fields.append({"path": at, "value": child})
            collect_host_fields(child, at)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            collect_host_fields(child, path + "/" + str(index))

with zipfile.ZipFile(a.archive) as z:
    assert len(z.namelist()) == len(set(z.namelist())), "Duplicate ZIP members"
    for member in z.namelist():
        if member.endswith(".json"):
            collect_host_fields(json.loads(z.read(member)), member)
    rb = z.read("wide-constants/report.json")
    r = json.loads(rb)
    assert r["schema"] == "ack-wide-integer-constant-errors-v1"
    assert r["status"] == "passed" and r["failures"] == []
    assert r["counts"] == {"checks": 145, "frontend_rejections": 48,
                            "frontend_acceptances": 97, "runtime_checks": 0, "failures": 0}
    assert r["required_model"] == {"int_bytes": 4, "long_long_bytes": 8}
    assert r["platform"] == "linux386" and r["execution_requested"] is False
    source = r["harness_source"]
    assert source["head"] == a.head, "Actual retained source differs from expected PR checkout"
    assert source["tree"] is None or source["tree"] == a.tree
    assert source["tracked_diff_sha256"] == sha(b""), "Nonempty tracked diff"
    assert all(s.startswith("?? ") for s in source["status"]), "Tracked checkout modification"
    script = git_bytes("tests/wide-integers/constant-errors.py")
    assert source["script"]["sha256"] == sha(script)
    assert source["script"]["bytes"] == len(script)
    assert r["compiler_source"]["declared_revision"] == a.head
    assert r["compiler_files_stable"] is True
    assert r["compiler_files_before"] == r["compiler_files_after"]
    assert len(r["cases"]) == len(r["commands"]) == 145
    assert len({c["name"] for c in r["cases"]}) == 145
    assert {c["command"] for c in r["cases"]} == set(range(145))

    def record(ref, prefix, category):
        path = pathlib.PurePosixPath(ref["path"])
        assert not path.is_absolute() and ".." not in path.parts
        data = z.read(prefix + "/" + str(path))
        assert len(data) == ref["bytes"] and sha(data) == ref["sha256"], str(path)
        counts[category] += 1
        return data

    outcomes = collections.Counter()
    for case in r["cases"]:
        assert case["passed"] is True and case["stage"] == "frontend-readable-em"
        record(case["source"], "wide-constants", "sources")
        cmd = r["commands"][case["command"]]
        assert cmd["timed_out"] is False and cmd["capture_stable"] is True
        assert cmd["signal_or_sanitizer_failure"] is False
        record(cmd["stdout"], "wide-constants", "stdout_streams")
        err = record(cmd["stderr"], "wide-constants", "stderr_streams")
        assert err.decode("utf-8", errors="replace") == cmd["stderr_text"]
        outcome = case["expected_outcome"]
        outcomes[outcome] += 1
        if outcome == "accept":
            assert cmd["returncode"] == 0
            record(case["artifact"], "wide-constants", "readable_em_outputs")
        else:
            assert outcome == "reject" and cmd["returncode"] > 0
            assert case["diagnostic"] in cmd["stderr_text"]
    assert outcomes == {"accept": 97, "reject": 48}

    controls = None
    process_member = "wide-constant-processes/report.json"
    if process_member in z.namelist():
        pb = z.read(process_member)
        pr = json.loads(pb)
        assert pr["schema"] == "ack-constant-process-controls-v1"
        assert pr["host_os"] == "nt" and pr["passed"] is True
        assert pr["helper_sha256"] == sha(script)
        assert pr["control_sha256"] == sha(git_bytes("tests/wide-integers/process-controls.py"))
        cases = {c["name"]: c for c in pr["cases"]}
        assert len(pr["cases"]) == 2 and set(cases) == {"normal", "timeout"}
        for c in cases.values():
            assert c["passed"] is True
            cmd = c["command"]
            assert cmd["capture_stable"] is True and cmd["signal_or_sanitizer_failure"] is False
            streams = {s: record(cmd[s], "wide-constant-processes", "process_streams")
                       for s in ("stdout", "stderr")}
            assert streams["stderr"].decode("utf-8", errors="replace") == cmd["stderr_text"]
            if c["name"] == "normal":
                assert cmd["returncode"] == 0 and cmd["timed_out"] is False
                assert streams == {"stdout": b"bounded capture\n", "stderr": b""}
            else:
                assert cmd["timed_out"] is True and cmd["process_tree_cleanup"] is True
                cleanup = cmd["cleanup"]
                assert cleanup["strategy"] == "windows-taskkill-tree"
                assert cleanup["confirmed"] is True and cleanup["leader_reaped"] is True
                assert cleanup["errors"] == [] and cleanup["returncode"] == 0
                assert c["parent_and_child_started"] is True and c["no_post_return_write"] is True
                hashes = {"capture." + s: sha(data) for s, data in streams.items()}
                assert c["capture_hashes_before"] == c["capture_hashes_after"] == hashes
        controls = {"passed": 2, "report_sha256": sha(pb),
                    "control_and_helper_match_git": True,
                    "timeout_cleanup_reported_confirmed": True,
                    "before_after_hashes_match_retained_streams": True}

limits = []
if source["tree"] is None:
    limits.append("Raw harness tree is null and is preserved as null; the missing-field cause is not established.")
if source["status"]:
    limits.append("Raw status retains the listed untracked generated files; tracked diff is empty. No clean-worktree claim is made.")
if limits:
    limits.append("An independent Git commit-tree comparison does not populate missing fields in the raw report.")
result = {
    "schema": "ack-w64-native-artifact-verification-v1",
    "verified_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "status": "verified_with_recorded_provenance_limits" if limits else "verified",
    "artifact_integrity": "passed", "case_checks": "passed",
    "run_id": meta["workflow_run"]["id"], "job_id": a.job_id, "job_name": a.job_name,
    "artifact_id": meta["id"], "artifact_file": a.archive.name,
    "artifact_bytes": len(raw), "artifact_sha256": digest, "github_digest_matches": True,
    "report_member": "wide-constants/report.json", "report_sha256": sha(rb),
    "harness_source": source, "harness_script_matches_git": True,
    "independently_verified_git_tree": git_tree,
    "compiler_source": r["compiler_source"],
    "compiler_fingerprints_stable": len(r["compiler_files_before"]),
    "compiler_binary_contents_independently_rehashed": False,
    "target_platform": r["platform"], "execution_requested": False,
    "case_counts": dict(outcomes), "independently_hashed_records": dict(counts),
    "process_controls": controls, "explicit_host_fields": host_fields,
    "host_architecture_inferred_from_runner_or_paths": False,
    "provenance_limits": limits,
    "verification_scope": "Retained frontend diagnostics and process-control evidence; no native target runtime or additional architecture claim."
}
a.output.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, separators=(",", ":")))
