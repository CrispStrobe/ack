"""Bounded DOS86 execution with the existing INT 21h test launcher.

DOSBox's exit status describes the emulator, not the DOS program.  A pass also
requires the launcher's exact DOS termination word and separate checked output
files.  This module is test infrastructure; no emulator is packaged with ACK.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "tests/occam/dos-runner.s"
DEPENDENCIES = ROOT / "tests/occam/dos-test-dependencies.json"
CONFIGURATION = ("[sdl]\nfullscreen=false\noutput=surface\n[cpu]\ncore=normal\ncycles=max\n"
                 "[mixer]\nnosound=true\n[midi]\nmididevice=none\n"
                 "[dos]\nxms=true\nems=true\numb=true\n")


def _sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _identity(path):
    path = Path(path).resolve(strict=True)
    return {"path": str(path), "sha256": _sha(path), "bytes": path.stat().st_size}


def _require(condition, message):
    if not condition:
        raise RuntimeError(message)


def _timeout(seconds):
    _require(isinstance(seconds, (int, float)) and math.isfinite(seconds) and seconds > 0,
             "DOS execution timeout must be a positive finite number")


def _write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def run_process(command, cwd, env, timeout):
    """Retain host bytes and terminate the process group on a bounded timeout."""
    _timeout(timeout)
    record = {"command": [str(arg) for arg in command], "timeoutSeconds": timeout, "exitCode": None,
              "timedOut": False, "stdoutHex": "", "stderrHex": ""}
    process = None
    try:
        process = subprocess.Popen(record["command"], cwd=cwd, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=(os.name == "posix"))
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            record["timedOut"] = True
            if os.name == "posix":
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                process.kill()
            stdout, stderr = process.communicate(timeout=5)
        record.update(exitCode=process.returncode, stdoutHex=stdout.hex(), stderrHex=stderr.hex())
    except (OSError, subprocess.TimeoutExpired) as error:
        record["error"] = str(error)
        if process is not None and process.poll() is None:
            process.kill()
            process.wait(timeout=5)
    return record


def evaluate_dos86_result(executed, files, expected_output):
    """Check retained guest bytes independently of the emulator host status.

    ``files`` maps actual directory entry names to bytes.  Fold DOS filenames
    only after detecting aliases, so two host files cannot supply ambiguous
    evidence.  Text comparison changes CRLF to LF and nothing else.
    """
    errors = []
    folded = {}
    for name, data in files.items():
        key = name.upper()
        if key in folded:
            errors.append("ambiguous DOS filename: " + key)
        else:
            folded[key] = data
    if executed.get("timedOut") is not False:
        errors.append("emulator did not complete within its timeout")
    if executed.get("exitCode") != 0:
        errors.append("emulator host exit was not zero")
    if executed.get("error"):
        errors.append("emulator process error: " + str(executed["error"]))
    actual = folded.get("STDOUT.TXT")
    stderr = folded.get("STDERR.TXT")
    result = folded.get("RESULT.BIN")
    expected = expected_output.encode("utf-8")
    if result != b"\x00\x00":
        errors.append("DOS termination word must be exactly 00 00")
    if actual is None or actual.replace(b"\r\n", b"\n") != expected:
        errors.append("DOS stdout does not exactly match the expected output")
    if stderr != b"":
        errors.append("DOS stderr must exist and be empty")
    return {"status": "failed" if errors else "passed", "errors": errors,
            "stdoutHex": None if actual is None else actual.hex(),
            "stderrHex": None if stderr is None else stderr.hex(),
            "dosResultHex": None if result is None else result.hex(),
            "stdout": None if actual is None else actual.decode("utf-8", errors="replace"),
            "stderr": None if stderr is None else stderr.decode("utf-8", errors="replace"),
            "normalizedOutput": None if actual is None else actual.replace(b"\r\n", b"\n").decode("utf-8", errors="replace"),
            "expectedOutput": expected_output, "expectedOutputHex": expected.hex(),
            "expectedExitCode": 0, "expectedDosResultHex": "0000",
            "guestExitStatusAvailable": True, "normalization": "CRLF to LF only"}


def _verify_files(records):
    for name, expected in records.items():
        path = Path(expected["path"])
        _require(path.is_file() and _identity(path) == expected,
                 "DOS runner input changed: " + name)


def verify_dos86_runner(runner):
    """Recheck prepared inputs and pinned shared libraries at the final gate."""
    _verify_files(runner["immutableFiles"])
    _verify_files(runner.get("dependencyFiles", {}))
    _require(os.environ.get("LD_LIBRARY_PATH", "") == runner["libraryPath"],
             "DOS runner library search path changed")


def verify_dos86_execution(record, output):
    """Rehash retained guest/status bytes when the complete matrix closes."""
    output = Path(output)
    _require(record["status"] == "passed", "DOS86 execution did not pass")
    files = {}
    for path in output.iterdir():
        _require(not path.is_symlink(), "DOS evidence contains a symbolic link: " + path.name)
        if path.is_file() and path.name != "execution.json":
            files[path.name] = path.read_bytes()
    observed = {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                for name, data in sorted(files.items())}
    _require(observed == record["files"], "retained DOS execution files changed")
    checked = evaluate_dos86_result(record["runnerProcess"], files, record["expectedOutput"])
    _require(checked["status"] == "passed", "retained DOS result no longer passes")
    _require(json.loads((output / "execution.json").read_text()) == record,
             "retained DOS execution receipt changed")


def prepare_dos86_runner(native_ack, dosbox, flavor, output, timeout,
                         dependency_receipt=None):
    """Build and identify a fresh launcher using the matrix's native compiler."""
    _timeout(timeout)
    _require(flavor in ("dosbox", "dosbox-x"), "unsupported DOSBox flavor")
    native_ack = Path(native_ack).resolve(strict=True)
    dosbox = Path(shutil.which(str(dosbox)) or dosbox).resolve(strict=True)
    _require(native_ack.is_file() and os.access(native_ack, os.X_OK), "native ACK is not executable")
    _require(dosbox.is_file() and os.access(dosbox, os.X_OK), "DOSBox is not executable")
    output = Path(output).absolute()
    _require(not output.exists() and not output.is_symlink(), "use a fresh DOS runner directory")
    output.mkdir(parents=True, exist_ok=False)
    config = output / "dosbox.conf"
    config.write_text(CONFIGURATION)
    launcher = output / "RUNNER.COM"
    env = dict(os.environ, ACKDIR=str(native_ack.parent.parent),
               SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    report = {"status": "preparing", "kind": "dos86",
              "flavor": flavor, "command": [str(dosbox)], "sha256": _sha(dosbox),
              "normalizeCRLF": True, "guestExitStatusUnavailable": False,
              "configuration": CONFIGURATION, "libraryPath": os.environ.get("LD_LIBRARY_PATH", ""),
              "immutableFiles": {"compiler": _identity(native_ack), "emulator": _identity(dosbox),
                                 "launcherSource": _identity(LAUNCHER), "configuration": _identity(config),
                                 "adapter": _identity(Path(__file__))},
              "dependencyFiles": {}}
    try:
        revision, tree = subprocess.check_output(
            ["git", "log", "-1", "--format=%H%n%T"], cwd=ROOT, text=True, timeout=10).splitlines()
        report.update(sourceRevision=revision, sourceTree=tree)
        if dependency_receipt is not None:
            receipt_path = Path(dependency_receipt).resolve(strict=True)
            receipt = json.loads(receipt_path.read_text())
            _require(receipt.get("manifestSha256") == _sha(DEPENDENCIES),
                     "DOS provisioning receipt has a different dependency manifest")
            _require(receipt.get("dosboxSha256") == report["sha256"],
                     "DOS provisioning receipt identifies a different emulator")
            _require(receipt.get("headlessDosProbe", {}).get("exitCode") == 0
                     and receipt["headlessDosProbe"].get("outputHex") == b"DOS-DEPENDENCIES-OK\r\n".hex(),
                     "DOS provisioning receipt has no passing headless probe")
            report["immutableFiles"].update(dependencyReceipt=_identity(receipt_path),
                                           dependencyManifest=_identity(DEPENDENCIES),
                                           dependencyFetcher=_identity(ROOT / "scripts/fetch-dos-test-deps.py"))
            shared = receipt.get("hostSharedLibrarySha256")
            _require(isinstance(shared, dict) and shared, "DOS dependency receipt omits shared libraries")
            for name, digest in shared.items():
                identity = _identity(Path(name))
                _require(identity["sha256"] == digest, "DOS shared library differs from provisioning: " + name)
                report["dependencyFiles"][name] = identity
            report["dependencyReceipt"] = receipt
        version = run_process([dosbox, "-version"], output, env, min(timeout, 10))
        report["version"] = version
        version_bytes = bytes.fromhex(version["stdoutHex"]) + bytes.fromhex(version["stderrHex"])
        _require(version["exitCode"] in (0, 1) and not version["timedOut"] and not version.get("error")
                 and b"dosbox" in version_bytes.lower(), "DOSBox version probe failed")
        command = [native_ack, "-mmsdos86", "-o", launcher, LAUNCHER]
        report["compileLauncher"] = run_process(command, output, env, timeout)
        compiled = report["compileLauncher"]
        _require(compiled["exitCode"] == 0 and not compiled["timedOut"] and not compiled.get("error")
                 and launcher.is_file() and launcher.stat().st_size > 0, "could not build the DOS86 launcher")
        report["immutableFiles"]["launcher"] = _identity(launcher)
        verify_dos86_runner(report)
        report["status"] = "available"
    except BaseException as error:
        report.update(status="failed", error=str(error))
        raise
    finally:
        _write_json(output / "preparation.json", report)
    return report


def execute_dos86_artifact(artifact, expected_output, runner, output, timeout):
    """Execute unchanged emitted bytes in an isolated fresh mounted directory."""
    report = {"status": "failed", "runner": runner["kind"], "errors": [],
              "expectedOutput": expected_output, "expectedExitCode": 0,
              "expectedDosResultHex": "0000", "guestExitStatusAvailable": True}
    output = Path(output).absolute()
    created = False
    try:
        _timeout(timeout)
        _require(runner["status"] == "available", "DOS86 runner is unavailable")
        _require(not output.exists() and not output.is_symlink(),
                 "use a fresh DOS execution directory; existing results are stale")
        _require(not any(character in str(output) for character in ('"', '\n', '\r', '\0')),
                 "DOS mount path contains unsupported command characters")
        _verify_files(runner["immutableFiles"])
        _require(os.environ.get("LD_LIBRARY_PATH", "") == runner["libraryPath"],
                 "DOS runner library search path changed")
        artifact = Path(artifact).resolve(strict=True)
        original = _identity(artifact)
        output.mkdir(parents=True, exist_ok=False)
        created = True
        copied = {}
        for name, path in (("TEST.COM", artifact),
                           ("RUNNER.COM", Path(runner["immutableFiles"]["launcher"]["path"])),
                           ("dosbox.conf", Path(runner["immutableFiles"]["configuration"]["path"]))):
            destination = output / name
            shutil.copyfile(path, destination)
            copied[name] = _identity(destination)
        _require(copied["TEST.COM"]["sha256"] == original["sha256"], "copied DOS artifact differs")
        batch = output / "RUN.BAT"
        batch.write_bytes(b"@echo off\r\nRUNNER.COM\r\nexit\r\n")
        copied["RUN.BAT"] = _identity(batch)
        report.update(artifact=original, inputFiles=copied,
                      launcherSha256=copied["RUNNER.COM"]["sha256"],
                      configurationSha256=copied["dosbox.conf"]["sha256"],
                      emulatorSha256=runner["sha256"], timeoutSeconds=timeout)
        flags = ["-fastlaunch"] if runner["flavor"] == "dosbox-x" else []
        command = [*runner["command"], *flags, "-conf", output / "dosbox.conf",
                   "-c", 'mount c "' + str(output) + '"', "-c", "c:", "-c", "RUN.BAT"]
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        executed = run_process(command, output, env, timeout)
        report.update(command=executed["command"], exitCode=executed["exitCode"],
                      timedOut=executed["timedOut"], runnerProcess=executed)
        _write_json(output / "host-process.json", executed)
        (output / "host-stdout.bin").write_bytes(bytes.fromhex(executed["stdoutHex"]))
        (output / "host-stderr.bin").write_bytes(bytes.fromhex(executed["stderrHex"]))
        files = {}
        for path in output.iterdir():
            _require(not path.is_symlink(), "DOS execution created a symbolic link: " + path.name)
            if path.is_file():
                files[path.name] = path.read_bytes()
        report.update(evaluate_dos86_result(executed, files, expected_output))
        report["files"] = {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                           for name, data in sorted(files.items())}
        _verify_files(copied)
        _verify_files(runner["immutableFiles"])
        _require(_identity(artifact) == original, "emitted DOS artifact changed during execution")
    except (OSError, RuntimeError, ValueError) as error:
        report["status"] = "failed"
        report["errors"].append(str(error))
    finally:
        if created:
            _write_json(output / "execution.json", report)
    return report
