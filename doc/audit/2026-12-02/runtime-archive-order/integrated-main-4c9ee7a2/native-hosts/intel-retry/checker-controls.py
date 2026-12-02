#!/usr/bin/env python3
"""Exercise retry-verifier rejection controls; never claim CI qualification."""

import argparse
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import warnings
import zipfile


sys.dont_write_bytecode = True

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    helper = Path(__file__).with_name("verify-retry.py")
    spec = importlib.util.spec_from_file_location("ack_retry_checker_controls", helper)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    original = verifier.git(args.repo, "show", verifier.SOURCE + ":.github/workflows/ccpp.yml")
    _, script = verifier.make_block(original.split(b"  build-macos:\n", 1)[1].split(b"  build-windows:\n", 1)[0])
    lines = [b"+ " + line for line in script.splitlines()]
    log = b"compiler output: + gmake\n+ unrelated-child-diagnostic\n" + b"\n".join(lines) + b"\n"
    rows = []

    def control(name, operation, rejection=None):
        try:
            operation()
        except ValueError as error:
            if rejection is None or rejection not in str(error):
                raise
            rows.append({"name": name, "expected": "rejection", "observed": str(error), "passed": True})
        else:
            verifier.require(rejection is None, "negative control accepted: " + name)
            rows.append({"name": name, "expected": "acceptance", "passed": True})

    binding = {"schema_version": 1, "workflow_head": "a" * 40, "workflow_tree": "b" * 40,
               "run_id": 1, "job_id": 2, "run_attempt": 1,
               "artifacts": dict(zip(verifier.ROLES, range(3, 8)))}
    names = verifier.artifact_names(binding)
    metadata = {"total_count": 5, "artifacts": [
        {"id": binding["artifacts"][role], "name": name, "expired": False,
         "workflow_run": {"id": 1, "head_sha": "a" * 40, "head_branch": verifier.BRANCH,
                          "repository_id": 1476300213, "head_repository_id": 1476300213}}
        for role, name in names.items()]}
    control("synthetic binding accepted", lambda: verifier.validate_binding(binding))
    control("synthetic artifact inventory accepted", lambda: verifier.validate_artifact_inventory(binding, metadata))
    bad = copy.deepcopy(metadata)
    bad["artifacts"][0]["workflow_run"]["head_sha"] = "c" * 40
    control("wrong workflow head rejected", lambda: verifier.validate_artifact_inventory(binding, bad), "provenance")
    bad_id = copy.deepcopy(metadata)
    bad_id["artifacts"][0]["id"] = 999
    control("unbound artifact ID rejected", lambda: verifier.validate_artifact_inventory(binding, bad_id), "ID mismatch")
    bad_attempt = {**binding, "run_attempt": 2}
    control("unexpected run attempt rejected", lambda: verifier.validate_binding(bad_attempt), "new push")
    incomplete = {"total_count": 5, "artifacts": metadata["artifacts"][:-1]}
    control("incomplete inventory rejected", lambda: verifier.validate_artifact_inventory(binding, incomplete), "five-artifact")

    with tempfile.TemporaryDirectory(prefix="ack-intel-retry-checker-") as temporary:
        root = Path(temporary)

        def artifact(script_bytes=script, log_bytes=log, duplicate=False):
            path = root / "commands.zip"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr("build-and-regressions.sh", script_bytes)
                    archive.writestr("build-and-regressions.log", log_bytes)
                    if duplicate:
                        archive.writestr("build-and-regressions.log", log_bytes)
            identity = verifier.record(path.read_bytes())
            row = {"id": 7, "name": names["command_log"], "size_in_bytes": identity["bytes"],
                   "digest": "sha256:" + identity["sha256"]}
            return path, row

        control("pinned script and traces accepted with unrelated diagnostics",
                lambda: verifier.audit_command_zip(*artifact(), script))
        control("rehashed changed script rejected",
                lambda: verifier.audit_command_zip(*artifact(script.replace(b"gmake\n", b"true\n", 1)), script),
                "script differs")
        control("missing command trace rejected",
                lambda: verifier.audit_command_zip(*artifact(log_bytes=b"\n".join(lines[:-1])), script), "17 command traces")
        control("reordered command traces rejected",
                lambda: verifier.audit_command_zip(*artifact(log_bytes=b"\n".join(lines[:-2] + lines[-2:][::-1])), script),
                "17 command traces")
        control("duplicate command trace rejected",
                lambda: verifier.audit_command_zip(*artifact(log_bytes=log + lines[-1] + b"\n"), script), "17 command traces")
        control("command substrings do not substitute for trace lines",
                lambda: verifier.audit_command_zip(*artifact(log_bytes=b"\n".join(b"output: " + line for line in lines)), script),
                "17 command traces")
        control("duplicate ZIP member rejected",
                lambda: verifier.audit_command_zip(*artifact(duplicate=True), script), "exact membership")
        path, wrong_digest = artifact()
        wrong_digest["digest"] = "sha256:" + "0" * 64
        control("unrepaired artifact digest rejected",
                lambda: verifier.audit_command_zip(path, wrong_digest, script), "size/digest")
        host, _ = verifier.load_helper("ack_retry_cancelled_control", "verify-intel-host.py")
        previous = verifier.FALLBACK
        control("actual cancelled first job rejected by strict host verifier", lambda: verifier.invoke(host, [
            "--zip", previous / "source-host-artifact.zip", "--metadata", previous / "final-artifacts.json",
            "--run", previous / "final-run.json", "--jobs", previous / "final-jobs.json",
            "--head-runs", previous / "final-head-runs.json", "--output", root / "host"]),
            "whole-job qualification did not succeed")

    report = {"schema_version": 1, "scope": "Verifier controls only; synthetic command artifacts plus actual cancelled-job rejection. No successful retry, compiler execution or host qualification is claimed.",
              "helper": verifier.record(helper.read_bytes()), "pinned_command_script": verifier.record(script),
              "controls": rows, "control_count": len(rows), "passed": True,
              "qualification_passed": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("scope", "control_count", "passed", "qualification_passed")}, indent=2))


if __name__ == "__main__":
    main()
