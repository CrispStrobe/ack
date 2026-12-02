import datetime
import json
import os
from pathlib import Path
import platform
import subprocess

def capture(*args):
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return {"command": list(args), "exit_code": result.returncode,
            "stdout": result.stdout.strip(), "stderr": result.stderr.strip()}

checks = {
    "commit": capture("git", "rev-parse", "HEAD"),
    "tree": capture("git", "rev-parse", "HEAD^{tree}"),
    "status_including_ignored": capture("git", "status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching"),
    "uname_system": capture("uname", "-s"),
    "uname_machine": capture("uname", "-m"),
    "sw_vers": capture("sw_vers"),
    "arm64_capable": capture("sysctl", "-n", "hw.optional.arm64"),
    "rosetta_translated": capture("sysctl", "-n", "sysctl.proc_translated"),
}
expected_commit = "4c9ee7a2d19df66f12568a034bdc3f3c14e91806"
expected_tree = "e27db8a8af3c55047fb039f924e5cc19737e8903"
failures = []
for key in ("commit", "tree", "status_including_ignored", "uname_system", "uname_machine", "sw_vers"):
    if checks[key]["exit_code"] != 0:
        failures.append(key + " command failed")
expected = {"commit": expected_commit, "tree": expected_tree,
            "status_including_ignored": "", "uname_system": "Darwin", "uname_machine": "x86_64"}
for key, value in expected.items():
    if checks[key]["stdout"] != value:
        failures.append(key + " mismatch")
if platform.system() != "Darwin" or platform.machine() != "x86_64":
    failures.append("Python host platform mismatch")
if os.environ.get("RUNNER_OS") != "macOS" or os.environ.get("RUNNER_ARCH") != "X64":
    failures.append("Actions runner platform mismatch")
if any(checks[key]["stdout"] == "1" for key in ("arm64_capable", "rosetta_translated")):
    failures.append("Apple Silicon or Rosetta detected")
if os.environ.get("GITHUB_EVENT_NAME") != "push" or os.environ.get("GITHUB_REF") != "refs/heads/ci/macos-intel-4c9ee7a2-20261202":
    failures.append("Unexpected triggering event/ref")
if os.environ.get("GITHUB_REPOSITORY") != "CrispStrobe/ack":
    failures.append("Unexpected repository")
receipt = {
    "schema_version": 1, "scope": "Intel macOS only; no arm64 qualification",
    "recorded_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "expected_source": {"commit": expected_commit, "tree": expected_tree},
    "source_and_host_commands": checks,
    "python_host": {"system": platform.system(), "machine": platform.machine(), "version": platform.python_version()},
    "ci": {key: os.environ.get(key) for key in (
        "GITHUB_REPOSITORY", "GITHUB_WORKFLOW", "GITHUB_WORKFLOW_REF", "GITHUB_WORKFLOW_SHA",
        "GITHUB_EVENT_NAME", "GITHUB_REF", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB",
        "RUNNER_OS", "RUNNER_ARCH", "RUNNER_NAME", "ImageOS", "ImageVersion")},
    "passed": not failures, "failures": failures,
}
output = Path(os.environ["RUNNER_TEMP"]) / "ack-intel-macos-qualification" / "source-host.json"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
print(json.dumps(receipt, indent=2))
if failures:
    raise SystemExit("Source/host qualification failed: " + "; ".join(failures))
