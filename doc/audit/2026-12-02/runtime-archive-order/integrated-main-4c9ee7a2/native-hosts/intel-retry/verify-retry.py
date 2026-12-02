#!/usr/bin/env python3
"""Audit one successful Intel retry using explicit immutable run/artifact bindings.

This composes the reviewed first-attempt verifiers without changing them. The
compiler source, branch, original command list and host remain fixed; only the
retry's workflow/run/job/artifact identities are supplied in --binding JSON.
No compiler, test or target program is executed by this audit.
"""

import argparse
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import zipfile


sys.dont_write_bytecode = True

SOURCE = "4c9ee7a2d19df66f12568a034bdc3f3c14e91806"
SOURCE_TREE = "e27db8a8af3c55047fb039f924e5cc19737e8903"
BRANCH = "ci/macos-intel-4c9ee7a2-20261202"
WORKFLOW = "ACK Intel macOS qualification (4c9ee7a2)"
LOG_STEP = "Preserve build and regression command log"
ROLES = ("source_host", "mips", "optimizer", "em_metadata", "command_log")
FALLBACK = Path(__file__).resolve().parent.parent / "intel-fallback"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def record(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def validate_binding(binding):
    require(set(binding) == {"schema_version", "workflow_head", "workflow_tree", "run_id",
                             "job_id", "run_attempt", "artifacts"}, "binding field inventory")
    require(type(binding["schema_version"]) is int and binding["schema_version"] == 1,
            "binding schema version")
    for key in ("workflow_head", "workflow_tree"):
        require(isinstance(binding[key], str) and re.fullmatch(r"[0-9a-f]{40}", binding[key]),
                "invalid binding: " + key)
    for key in ("run_id", "job_id", "run_attempt"):
        require(type(binding[key]) is int and binding[key] > 0, "invalid binding: " + key)
    require(binding["run_attempt"] == 1, "this retry uses a new push, not a workflow rerun")
    require(set(binding["artifacts"]) == set(ROLES), "artifact binding roles")
    ids = list(binding["artifacts"].values())
    require(all(type(value) is int and value > 0 for value in ids) and len(set(ids)) == len(ROLES),
            "artifact IDs must be positive and unique")


def artifact_names(binding):
    head, run = binding["workflow_head"], binding["run_id"]
    return {
        "source_host": f"ack-intel-macos-source-host-4c9ee7a2-{run}-1",
        "mips": "ack-mips-tables-macos-" + head,
        "optimizer": "ack-em-opt-binary-macos-" + head,
        "em_metadata": "ack-em-library-reproducibility-macos-" + head,
        "command_log": f"ack-intel-macos-command-log-4c9ee7a2-{run}-1",
    }


def validate_artifact_inventory(binding, metadata):
    names = artifact_names(binding)
    rows = metadata["artifacts"]
    require(metadata["total_count"] == len(rows) == len(ROLES), "complete five-artifact inventory")
    require(len({row["id"] for row in rows}) == len(rows), "duplicate artifact ID")
    require(len({row["name"] for row in rows}) == len(rows), "duplicate artifact name")
    require({row["name"] for row in rows} == set(names.values()), "unexpected or missing artifact")
    selected = {}
    for role, name in names.items():
        row = next(row for row in rows if row["name"] == name)
        require(row["id"] == binding["artifacts"][role], "bound artifact ID mismatch: " + role)
        run = row["workflow_run"]
        require(run["id"] == binding["run_id"] and run["head_sha"] == binding["workflow_head"]
                and run["head_branch"] == BRANCH and run["repository_id"] == 1476300213
                and run["head_repository_id"] == 1476300213 and row["expired"] is False,
                "artifact provenance mismatch: " + role)
        selected[role] = row
    return selected


def git(repo, *arguments):
    return subprocess.check_output(["git", "-C", str(repo), *arguments],
                                   env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})


def make_block(workflow):
    matches = re.findall(rb"^    - name: make\n(.*?)(?=^    - |^  [a-z]|\Z)", workflow, re.M | re.S)
    require(len(matches) == 1, "unique Mac make step")
    run = re.search(rb"^      run: \|\n((?:        [^\n]*\n)+)", matches[0], re.M)
    require(run is not None, "literal make command block")
    return matches[0], b"".join(line[8:] for line in run[1].splitlines(keepends=True))


def pinned_commands(repo, binding):
    require(git(repo, "rev-parse", SOURCE + "^{tree}").strip().decode() == SOURCE_TREE,
            "fixed compiler source tree")
    require(git(repo, "rev-parse", binding["workflow_head"] + "^{tree}").strip().decode()
            == binding["workflow_tree"], "bound workflow Git tree")
    original = git(repo, "show", SOURCE + ":.github/workflows/ccpp.yml")
    mac = original.split(b"  build-macos:\n", 1)[1].split(b"  build-windows:\n", 1)[0]
    _, script = make_block(mac)
    require(len(script.splitlines()) == 17 and script.splitlines()[0] == b"gmake",
            "original 17-command workload")
    workflow = git(repo, "show", binding["workflow_head"] + ":.github/workflows/ccpp.yml")
    block, wrapper = make_block(workflow)
    expected = (
        b'set -euo pipefail\nqualification_dir="$RUNNER_TEMP/ack-intel-macos-qualification"\n'
        b'mkdir -p "$qualification_dir"\n'
        b'cat > "$qualification_dir/build-and-regressions.sh" <<\'ACK_COMMANDS\'\n'
        + script + b'ACK_COMMANDS\n'
        b'bash -e -o pipefail -x "$qualification_dir/build-and-regressions.sh" 2>&1 \\\n'
        b'  | tee "$qualification_dir/build-and-regressions.log"\n'
    )
    require(wrapper == expected, "workflow must execute the exact original block with fail-fast traced logging")
    require(b"      shell: bash\n" in block and b"      timeout-minutes: 55\n" in block,
            "bounded explicit Bash command step")
    require(b"    timeout-minutes: 60\n" in workflow, "bounded 60-minute job")
    return script, {"originalWorkflow": record(original), "retryWorkflow": record(workflow)}


def audit_command_zip(path, metadata, script):
    data = path.read_bytes()
    require(record(data) == {"bytes": metadata["size_in_bytes"],
                             "sha256": metadata["digest"].removeprefix("sha256:")}
            and metadata["digest"].startswith("sha256:"), "command artifact size/digest")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        require(len(members) == 2 and {item.filename for item in members}
                == {"build-and-regressions.sh", "build-and-regressions.log"},
                "command artifact exact membership")
        require(all(stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG) for item in members)
                and archive.testzip() is None, "command artifact regular files and CRC")
        files = {item.filename: archive.read(item) for item in members}
    require(files["build-and-regressions.sh"] == script, "command script differs from pinned main")
    expected = [b"+ " + line for line in script.splitlines()]
    require(len(set(expected)) == 17, "distinct original command traces")
    # Match complete Bash trace lines, not printed script text or substring
    # occurrences inside compiler output. Other nested diagnostics are ignored.
    trace = [(number, line) for number, line in enumerate(files["build-and-regressions.log"].splitlines(), 1)
             if line in set(expected)]
    require([line for _, line in trace] == expected, "all 17 command traces must occur exactly once and in order")
    return files, {"artifact": {"id": metadata["id"], "name": metadata["name"], **record(data)},
                   "script": record(script), "log": record(files["build-and-regressions.log"]),
                   "traces": [{"line": number, "command": line[2:].decode("ascii")}
                              for number, line in trace],
                   "scope": "Exact retained script and ordered Bash traces; command success is bound separately to the complete successful fail-fast CI job."}


def load_helper(name, relative):
    path = FALLBACK / relative
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module, {"path": path.relative_to(FALLBACK.parent).as_posix(), **record(path.read_bytes())}


def invoke(module, arguments):
    old_argv = sys.argv
    captured = io.StringIO()
    try:
        sys.argv = [module.__file__, *map(str, arguments)]
        with redirect_stdout(captured):
            result = module.main()
        require(result in (None, 0), "retained regression audit failed")
    finally:
        sys.argv = old_argv
    return captured.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "binding", "run", "jobs", "head-runs", "metadata", "host-zip",
                 "mips-zip", "optimizer-zip", "em-zip", "command-zip", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    result = {"schema_version": 1, "status": "failed", "qualification_passed": False,
              "compiled_source": SOURCE, "compiled_source_tree": SOURCE_TREE,
              "scope": "Exact-source Intel macOS retry, complete original job plus retained artifact audits; no arm64 qualification.",
              "errors": []}
    try:
        binding, metadata = read_json(args.binding), read_json(args.metadata)
        validate_binding(binding)
        result["binding"] = binding
        selected = validate_artifact_inventory(binding, metadata)
        script, workflow_identity = pinned_commands(args.repo, binding)
        files, command_audit = audit_command_zip(args.command_zip, selected["command_log"], script)
        # Retain this independently verified evidence even if a later component
        # fails; the aggregate qualification stays false until every gate passes.
        for name, data in files.items():
            (args.output / name).write_bytes(data)
        target = args.output / "command-artifact.zip"
        if args.command_zip.resolve() != target.resolve():
            shutil.copyfile(args.command_zip, target)
        result.update(workflow=workflow_identity, command_artifact=command_audit)
        host, host_identity = load_helper("ack_retry_host", "verify-intel-host.py")
        mips, mips_identity = load_helper("ack_retry_mips", "verify-mips-artifact.py")
        regressions, regression_identity = load_helper("ack_retry_regressions", "regressions/verify-regressions.py")
        host.HEAD, host.WORKFLOW_TREE = binding["workflow_head"], binding["workflow_tree"]
        host.RUN, host.JOB = binding["run_id"], binding["job_id"]
        host.EXPECTED_STEPS = [*host.EXPECTED_STEPS[:11], LOG_STEP, *host.EXPECTED_STEPS[11:]]
        mips.WORKFLOW_HEAD, mips.RUN = binding["workflow_head"], binding["run_id"]
        mips.ARTIFACT = binding["artifacts"]["mips"]
        regressions.HEAD, regressions.RUN = binding["workflow_head"], binding["run_id"]
        console = invoke(host, ["--zip", args.host_zip, "--metadata", args.metadata, "--run", args.run,
                               "--jobs", args.jobs, "--head-runs", args.head_runs, "--output", args.output / "host"])
        mips_metadata = args.output / "mips-artifact-metadata.json"
        mips_metadata.write_text(json.dumps(selected["mips"], indent=2) + "\n")
        console += invoke(mips, ["--repo", args.repo, "--zip", args.mips_zip, "--metadata", mips_metadata,
                                "--output", args.output / "mips"])
        console += invoke(regressions, ["--repo", args.repo, "--metadata", args.metadata,
                                       "--optimizer-zip", args.optimizer_zip, "--em-zip", args.em_zip,
                                       "--output", args.output / "regressions"])
        (args.output / "component-audit-console.log").write_text(console)
        inputs = {key: record(getattr(args, key).read_bytes())
                  for key in ("binding", "run", "jobs", "head_runs", "metadata")}
        result.update(status="passed", qualification_passed=True, workflow=workflow_identity,
                      command_artifact=command_audit, input_files=inputs,
                      reused_verifiers=[host_identity, mips_identity, regression_identity],
                      verifier=record(Path(__file__).read_bytes()),
                      component_audits={key: record((args.output / path).read_bytes()) for key, path in
                                       (("host", "host/host-audit.json"), ("mips", "mips/mips-artifact-audit.json"),
                                        ("regressions", "regressions/audit.json"))})
    except Exception as error:
        result["errors"].append(str(error))
    (args.output / "retry-audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("status", "qualification_passed", "errors")}, indent=2))
    return 0 if result["qualification_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
