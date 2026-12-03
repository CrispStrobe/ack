"""Bounded DOS86/DOS386 execution with the existing INT 21h test launcher.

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
import threading
import time


ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "tests/occam/dos-runner.s"
DPMI_PROBE = ROOT / "tests/wasm/dos-dpmi-probe.s"
DEPENDENCIES = ROOT / "tests/occam/dos-test-dependencies.json"
# Host bytes retained per stream. A guest that faults can make DOSBox log an
# unhandled interrupt on every instruction (hundreds of MB before a timeout);
# the rest is drained and counted, never held in memory or written to disk.
MAX_HOST_BYTES = 1 << 20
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


def _drain(stream, retained):
    """Keep the first MAX_HOST_BYTES of a pipe and count the rest."""
    try:
        while True:
            chunk = stream.read(65536)
            with retained["lock"]:
                if not chunk:
                    retained["eof"] = True
                    return
                room = MAX_HOST_BYTES - len(retained["data"])
                if room > 0:
                    retained["data"] += chunk[:room]
                retained["total"] += len(chunk)
    except (OSError, ValueError) as error:
        with retained["lock"]:
            retained["error"] = str(error)


def run_process(command, cwd, env, timeout):
    """Bound process completion and capture EOF by one deadline."""
    _timeout(timeout)
    record = {"command": [str(arg) for arg in command], "timeoutSeconds": timeout, "exitCode": None,
              "timedOut": False, "stdoutHex": "", "stderrHex": ""}
    process = None
    streams = {name: {"data": b"", "total": 0, "eof": False, "error": None,
                      "lock": threading.Lock()} for name in ("stdout", "stderr")}
    readers = {}
    deadline = time.monotonic() + timeout

    def problem(message):
        record["error"] = "; ".join(filter(None, (record.get("error"), message)))

    try:
        process = subprocess.Popen(record["command"], cwd=cwd, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=(os.name == "posix"))
        for name, retained in streams.items():
            reader = threading.Thread(target=_drain, args=(getattr(process, name), retained), daemon=True)
            reader.start()
            readers[name] = reader
        process.wait(timeout=max(0, deadline - time.monotonic()))
        for reader in readers.values():
            reader.join(timeout=max(0, deadline - time.monotonic()))
        # A successful direct child can leave descendants holding its pipes.
        # Until both readers see EOF, capture is still part of the command.
        if any(reader.is_alive() for reader in readers.values()):
            record["timedOut"] = True
    except subprocess.TimeoutExpired:
        record["timedOut"] = True
    except (OSError, RuntimeError) as error:
        problem(str(error))

    incomplete = (len(readers) != 2 or any(reader.is_alive() for reader in readers.values())
                  or any(not stream["eof"] or stream["error"] for stream in streams.values()))
    if process is not None and (record["timedOut"] or record.get("error") or incomplete):
        cleanup_deadline = time.monotonic() + 5
        try:
            if os.name == "posix":
                # The session leader may already have exited. Its process group
                # still owns descendants that inherited the capture pipes.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            elif process.poll() is None:
                # Preserve the existing non-POSIX direct-process limit. If a
                # descendant keeps a pipe open, incomplete capture is an error.
                process.kill()
            process.wait(timeout=max(0, cleanup_deadline - time.monotonic()))
        except (OSError, subprocess.TimeoutExpired) as error:
            problem("process cleanup failed: " + str(error))
        for reader in readers.values():
            reader.join(timeout=max(0, cleanup_deadline - time.monotonic()))

    record["exitCode"] = process.poll() if process is not None else None
    record["captureComplete"] = (len(readers) == 2
                                 and all(not reader.is_alive() for reader in readers.values())
                                 and all(stream["eof"] and not stream["error"] for stream in streams.values()))
    if not record["captureComplete"]:
        problem("host capture did not reach EOF on both streams within bounded cleanup")
    for name, retained in streams.items():
        # A failed/incomplete capture can still have a live daemon reader.
        # Snapshot its prefix and count together; its record always fails.
        with retained["lock"]:
            data, total, error = retained["data"], retained["total"], retained["error"]
        record[name + "Hex"] = data.hex()
        record[name + "Bytes"] = total
        record[name + "Truncated"] = total > len(data)
        if error:
            problem(name + " capture failed: " + error)
        if process is not None and (name not in readers or not readers[name].is_alive()):
            try:
                getattr(process, name).close()
            except OSError as error:
                problem(name + " capture close failed: " + str(error))
    return record


def evaluate_dos_result(executed, files, expected_output, *, target="msdos86", expected_exit=0):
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
    _require(isinstance(expected_exit, int) and 0 <= expected_exit <= 255, "invalid expected DOS exit")
    # INT 21h AH=4Dh: AL is the program's exit code, AH 0 a normal termination.
    word = bytes((expected_exit, 0))
    if result != word:
        errors.append("DOS termination word must be exactly " + word.hex(" "))
    if actual is None or actual.replace(b"\r\n", b"\n") != expected:
        errors.append("DOS stdout does not exactly match the expected output")
    if stderr != b"":
        errors.append("DOS stderr must exist and be empty")
    startup = {}
    if target == "msdos386":
        marker = folded.get("DPMIOK.TXT")
        probe = folded.get("DPMI.BIN")
        startup_output = folded.get("DPMIOUT.TXT")
        if marker != b"READY\r\n":
            errors.append("CWSDPMI startup and probe did not complete successfully")
        if "DPMIFAIL.TXT" in folded:
            errors.append("DOS batch recorded a DPMI startup failure")
        if startup_output is None:
            errors.append("CWSDPMI startup output must be retained")
        if (probe is None or len(probe) != 4 or probe[:2] != b"\x00\x00"
                or not (int.from_bytes(probe[2:], "little") & 1)):
            errors.append("DPMI probe must report an installed 32-bit host")
        startup = {"dpmiStartup": {
            "markerHex": None if marker is None else marker.hex(),
            "probeHex": None if probe is None else probe.hex(),
            "stdoutHex": None if startup_output is None else startup_output.hex(),
            "failureMarkerPresent": "DPMIFAIL.TXT" in folded}}
    elif target != "msdos86":
        errors.append("unsupported DOS execution target")
    return {"status": "failed" if errors else "passed", "errors": errors,
            "stdoutHex": None if actual is None else actual.hex(),
            "stderrHex": None if stderr is None else stderr.hex(),
            "dosResultHex": None if result is None else result.hex(),
            "stdout": None if actual is None else actual.decode("utf-8", errors="replace"),
            "stderr": None if stderr is None else stderr.decode("utf-8", errors="replace"),
            "normalizedOutput": None if actual is None else actual.replace(b"\r\n", b"\n").decode("utf-8", errors="replace"),
            "expectedOutput": expected_output, "expectedOutputHex": expected.hex(),
            "expectedExitCode": expected_exit, "expectedDosResultHex": word.hex(),
            "guestExitStatusAvailable": True, "normalization": "CRLF to LF only", **startup}


def _verify_files(records):
    for name, expected in records.items():
        path = Path(expected["path"])
        _require(path.is_file() and _identity(path) == expected,
                 "DOS runner input changed: " + name)


def verify_dos_runner(runner):
    """Recheck prepared inputs and pinned shared libraries at the final gate."""
    _verify_files(runner["immutableFiles"])
    _verify_files(runner.get("dependencyFiles", {}))
    _require(os.environ.get("LD_LIBRARY_PATH", "") == runner["libraryPath"],
             "DOS runner library search path changed")


def verify_dos_execution(record, output):
    """Rehash retained guest/status bytes when the complete matrix closes."""
    output = Path(output)
    _require(record["status"] == "passed", "DOS execution did not pass")
    files = {}
    for path in output.iterdir():
        _require(not path.is_symlink(), "DOS evidence contains a symbolic link: " + path.name)
        if path.is_file() and path.name != "execution.json":
            files[path.name] = path.read_bytes()
    observed = {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                for name, data in sorted(files.items())}
    _require(observed == record["files"], "retained DOS execution files changed")
    target = "msdos386" if record.get("runner") == "dos386" else "msdos86"
    _require(record.get("target", target) == target, "DOS execution target disagrees with its runner")
    checked = evaluate_dos_result(record["runnerProcess"], files, record["expectedOutput"], target=target,
                                  expected_exit=record.get("expectedExitCode", 0))
    _require(checked["status"] == "passed", "retained DOS result no longer passes")
    _require(json.loads((output / "execution.json").read_text()) == record,
             "retained DOS execution receipt changed")


def prepare_dos_runner(native_ack, dosbox, flavor, output, timeout,
                       dependency_receipt=None, *, target="msdos86", cwsdpmi=None):
    """Build and identify a fresh launcher using the matrix's native compiler."""
    _timeout(timeout)
    _require(target in ("msdos86", "msdos386"), "unsupported DOS execution target")
    _require(flavor in ("dosbox", "dosbox-x"), "unsupported DOSBox flavor")
    _require(target == "msdos386" or cwsdpmi is None, "DOS86 does not use CWSDPMI")
    if target == "msdos386":
        _require(cwsdpmi is not None, "DOS386 requires a CWSDPMI executable")
        cwsdpmi = Path(cwsdpmi).resolve(strict=True)
        _require(cwsdpmi.is_file() and cwsdpmi.stat().st_size > 0, "CWSDPMI executable is missing or empty")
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
    report = {"status": "preparing", "kind": "dos386" if target == "msdos386" else "dos86",
              "target": target, "programName": "TEST.EXE" if target == "msdos386" else "TEST.COM",
              "flavor": flavor, "command": [str(dosbox)], "sha256": _sha(dosbox),
              "normalizeCRLF": True, "guestExitStatusUnavailable": False,
              "configuration": CONFIGURATION, "libraryPath": os.environ.get("LD_LIBRARY_PATH", ""),
              "immutableFiles": {"compiler": _identity(native_ack), "emulator": _identity(dosbox),
                                 "launcherSource": _identity(LAUNCHER), "configuration": _identity(config),
                                 "adapter": _identity(Path(__file__))},
              "dependencyFiles": {}}
    if target == "msdos386":
        report["immutableFiles"].update(cwsdpmi=_identity(cwsdpmi), dpmiProbeSource=_identity(DPMI_PROBE))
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
            if target == "msdos386":
                _require(receipt.get("cwsdpmiSha256") == report["immutableFiles"]["cwsdpmi"]["sha256"],
                         "DOS provisioning receipt identifies a different CWSDPMI executable")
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
        command = [native_ack, "-mmsdos86", "-o", launcher]
        if target == "msdos386":
            command.append("-DTARGET386=1")
        command.append(LAUNCHER)
        report["compileLauncher"] = run_process(command, output, env, timeout)
        compiled = report["compileLauncher"]
        _require(compiled["exitCode"] == 0 and not compiled["timedOut"] and not compiled.get("error")
                 and launcher.is_file() and launcher.stat().st_size > 0, "could not build the DOS launcher")
        report["immutableFiles"]["launcher"] = _identity(launcher)
        if target == "msdos386":
            probe = output / "DPMIPRB.COM"
            report["compileDpmiProbe"] = run_process(
                [native_ack, "-mmsdos86", "-o", probe, DPMI_PROBE], output, env, timeout)
            compiled = report["compileDpmiProbe"]
            _require(compiled["exitCode"] == 0 and not compiled["timedOut"] and not compiled.get("error")
                     and probe.is_file() and probe.stat().st_size > 0, "could not build the DPMI startup probe")
            report["immutableFiles"]["dpmiProbe"] = _identity(probe)
        verify_dos_runner(report)
        report["status"] = "available"
    except BaseException as error:
        report.update(status="failed", error=str(error))
        raise
    finally:
        _write_json(output / "preparation.json", report)
    return report


def execute_dos_artifact(artifact, expected_output, runner, output, timeout, expected_exit=0):
    """Execute unchanged emitted bytes in an isolated fresh mounted directory."""
    target = "msdos386" if runner["kind"] == "dos386" else "msdos86"
    report = {"status": "failed", "runner": runner["kind"], "target": target, "errors": [],
              "expectedOutput": expected_output, "expectedExitCode": expected_exit,
              "expectedDosResultHex": bytes((expected_exit, 0)).hex() if isinstance(expected_exit, int)
              and 0 <= expected_exit <= 255 else None, "guestExitStatusAvailable": True}
    output = Path(output).absolute()
    created = False
    try:
        _timeout(timeout)
        _require(runner["status"] == "available", "DOS runner is unavailable")
        _require(not output.exists() and not output.is_symlink(),
                 "use a fresh DOS execution directory; existing results are stale")
        _require(not any(character in str(output) for character in ('"', '\n', '\r', '\0')),
                 "DOS mount path contains unsupported command characters")
        _require(runner["kind"] in ("dos86", "dos386") and runner.get("target", target) == target,
                 "DOS runner has an inconsistent target")
        _verify_files(runner["immutableFiles"])
        _require(os.environ.get("LD_LIBRARY_PATH", "") == runner["libraryPath"],
                 "DOS runner library search path changed")
        artifact = Path(artifact).resolve(strict=True)
        original = _identity(artifact)
        output.mkdir(parents=True, exist_ok=False)
        created = True
        copied = {}
        program_name = "TEST.EXE" if target == "msdos386" else "TEST.COM"
        inputs = [(program_name, artifact),
                  ("RUNNER.COM", Path(runner["immutableFiles"]["launcher"]["path"])),
                  ("dosbox.conf", Path(runner["immutableFiles"]["configuration"]["path"]))]
        if target == "msdos386":
            inputs += [("CWSDPMI.EXE", Path(runner["immutableFiles"]["cwsdpmi"]["path"])),
                       ("DPMIPRB.COM", Path(runner["immutableFiles"]["dpmiProbe"]["path"]))]
        for name, path in inputs:
            destination = output / name
            shutil.copyfile(path, destination)
            copied[name] = _identity(destination)
        _require(copied[program_name]["sha256"] == original["sha256"], "copied DOS artifact differs")
        batch = output / "RUN.BAT"
        if target == "msdos386":
            batch.write_bytes(b"@echo off\r\nCWSDPMI -p -s- > DPMIOUT.TXT\r\n"
                              b"if errorlevel 1 goto dpmi_failed\r\n"
                              b"DPMIPRB.COM\r\nif errorlevel 1 goto dpmi_failed\r\n"
                              b"echo READY>DPMIOK.TXT\r\nRUNNER.COM\r\ngoto done\r\n"
                              b":dpmi_failed\r\necho FAILED>DPMIFAIL.TXT\r\n:done\r\nexit\r\n")
        else:
            batch.write_bytes(b"@echo off\r\nRUNNER.COM\r\nexit\r\n")
        copied["RUN.BAT"] = _identity(batch)
        report.update(artifact=original, inputFiles=copied,
                      launcherSha256=copied["RUNNER.COM"]["sha256"],
                      configurationSha256=copied["dosbox.conf"]["sha256"],
                      emulatorSha256=runner["sha256"], timeoutSeconds=timeout)
        if target == "msdos386":
            report.update(cwsdpmiSha256=copied["CWSDPMI.EXE"]["sha256"],
                          dpmiProbeSha256=copied["DPMIPRB.COM"]["sha256"])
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
        report.update(evaluate_dos_result(executed, files, expected_output, target=target,
                                          expected_exit=expected_exit))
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


# Keep the DOS86 API for existing callers and retained evidence replayers.
# Its protocol and prepared bytes are unchanged; both targets share one checker.
def evaluate_dos86_result(executed, files, expected_output):
    return evaluate_dos_result(executed, files, expected_output)


def prepare_dos86_runner(native_ack, dosbox, flavor, output, timeout, dependency_receipt=None):
    return prepare_dos_runner(native_ack, dosbox, flavor, output, timeout, dependency_receipt)


def execute_dos86_artifact(artifact, expected_output, runner, output, timeout, expected_exit=0):
    return execute_dos_artifact(artifact, expected_output, runner, output, timeout, expected_exit)


def verify_dos86_runner(runner):
    return verify_dos_runner(runner)


def verify_dos86_execution(record, output):
    return verify_dos_execution(record, output)
