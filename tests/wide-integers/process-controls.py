#!/usr/bin/env python3
"""Exercise bounded constant-check capture with real parent/child processes."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


HERE = Path(__file__).resolve()


def child(directory):
    (directory / "child.pid").write_text(str(os.getpid()))
    (directory / "child.ready").write_text("ready")
    while True:
        (directory / "activity").write_text(str(time.monotonic()))
        if (directory / "after-return").exists():
            (directory / "late-write").write_text("child survived capture")
        print("child stdout", flush=True)
        print("child stderr", file=sys.stderr, flush=True)
        time.sleep(0.05)


def parent(mode, directory):
    subprocess.Popen([sys.executable, str(HERE), "--child", str(directory)],
                     stdin=subprocess.DEVNULL)
    deadline = time.monotonic() + 10
    while not (directory / "child.ready").exists():
        if time.monotonic() > deadline:
            raise RuntimeError("child did not start")
        time.sleep(0.01)
    (directory / "parent.ready").write_text("ready")
    if mode == "signal":
        os.kill(os.getpid(), signal.SIGTERM)
    time.sleep(30)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def recover_child(directory):
    """Clean up a failed test without changing its recorded failure."""
    pidfile = directory / "child.pid"
    if not pidfile.is_file():
        return
    pid = int(pidfile.read_text())
    try:
        if os.name == "posix":
            os.kill(pid, signal.SIGKILL)
        else:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        parser.error("--output must be new or empty")
    output.mkdir(parents=True, exist_ok=True)
    helper_path = HERE.with_name("constant-errors.py")
    spec = importlib.util.spec_from_file_location("constant_errors", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    env = dict(os.environ, ACKDIR=str(output))
    report = {"schema": "ack-constant-process-controls-v1", "host_os": os.name,
              "helper_sha256": digest(helper_path), "control_sha256": digest(HERE), "cases": []}

    normal = output / "normal"
    normal.mkdir()
    result = helper.run_command([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'bounded capture\\n')"],
                                normal, env, 3, "capture")
    passed = (helper.healthy(result) and result["returncode"] == 0
              and (normal / "capture.stdout").read_bytes() == b"bounded capture\n"
              and (normal / "capture.stderr").read_bytes() == b"")
    report["cases"].append({"name": "normal", "passed": passed, "command": result})

    for mode in (["timeout", "signal"] if os.name == "posix" else ["timeout"]):
        directory = output / mode
        directory.mkdir()
        result = helper.run_command([sys.executable, str(HERE), "--parent", mode, str(directory)],
                                    directory, env, 3, "capture")
        before = {name: digest(directory / name) for name in ("capture.stdout", "capture.stderr")}
        (directory / "after-return").write_text("capture returned")
        time.sleep(0.4)
        after = {name: digest(directory / name) for name in before}
        stable = before == after and not (directory / "late-write").exists()
        started = (directory / "parent.ready").is_file() and (directory / "child.pid").is_file()
        passed = (started and stable and result["capture_stable"]
                  and result.get("cleanup", {}).get("confirmed", False)
                  and (result["timed_out"] if mode == "timeout" else result["returncode"] == -signal.SIGTERM))
        report["cases"].append({"name": mode, "passed": bool(passed), "command": result,
                                "parent_and_child_started": started, "capture_hashes_before": before,
                                "capture_hashes_after": after, "no_post_return_write": stable})
        if not passed:
            recover_child(directory)
    report["passed"] = all(case["passed"] for case in report["cases"])
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print("process-controls: %d/%d passed; %s" %
          (sum(case["passed"] for case in report["cases"]), len(report["cases"]), output / "report.json"))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        child(Path(sys.argv[2]))
    elif len(sys.argv) > 1 and sys.argv[1] == "--parent":
        parent(sys.argv[2], Path(sys.argv[3]))
    else:
        sys.exit(main())
