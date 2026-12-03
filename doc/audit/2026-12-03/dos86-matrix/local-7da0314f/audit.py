#!/usr/bin/env python3
"""Independently audit retained local DOS86 bytes without invoking gate helpers.

Run from the pinned ACK checkout. Requires retained package, staging, matrix
directories and identified dependencies. Does not compile or execute programs.
"""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import tarfile
import types
import zipfile

SOURCE = "7da0314f44e7902cfb914c183a2befd2158b3475"
BASE = "97d2f0310ecfcbdb0060d85c6d7a54d3e3b9b8cb"
LANGUAGES = ("c", "pascal", "modula2", "basic", "fortran", "occam")
HOSTS = ("node", "firefox", "webkit")
ORACLES = {
    "hello": ("c", "ACK wasm C/CPM\n"),
    "integers": ("c", "CP/M sum=21 factorial=720 wrap=0\n"),
    "pascal-hello": ("pascal", "ACK wasm Pascal/CPM\n"),
    "pascal-integers": ("pascal", "Pascal sum=127 factorial=720\n"),
    "modula2-hello": ("modula2", "ACK wasm Modula-2/CPM\n"),
    "modula2-integers": ("modula2", "Modula-2 sum=127 factorial=720\n"),
    "basic-hello": ("basic", "ACK wasm BASIC/CPM\n"),
    "basic-integers": ("basic", "BASIC sum= 91 factorial= 720 \n"),
    "fortran-hello": ("fortran", "ACK wasm Fortran\n"),
    "fortran-integers": ("fortran", "Fortran sum=  91 product= 720\n"),
    "occam-hello": ("occam", "ACK\n"),
    "occam-channels": ("occam", "100000\nABCD\n"),
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def read(path):
    return json.loads(path.read_text())


def git(root, *arguments):
    return subprocess.check_output(["git", "-C", str(root), *arguments])


def info(path, relative=None, mode=False):
    result = {"path": relative or str(path), "bytes": path.stat().st_size, "sha256": sha(path)}
    if mode:
        result.update(mode=stat.S_IMODE(path.stat().st_mode), type="file")
    return result


def check_info(path, record, label):
    require(path.is_file() and not path.is_symlink(), label + ": missing/nonregular " + str(path))
    require(path.stat().st_size == record["bytes"] and sha(path) == record["sha256"],
            label + ": bytes/hash mismatch " + str(path))


def inventory(directory, modes=False):
    result = []
    for path in sorted(directory.rglob("*")):
        require(not path.is_symlink(), "unexpected symlink: " + str(path))
        if path.is_file():
            relative = path.relative_to(directory).as_posix()
            if modes and relative == "share/ack/brickwright-build.json":
                continue
            result.append(info(path, relative, modes))
        else:
            require(path.is_dir(), "unsupported object: " + str(path))
    return result


def source_inventory(root):
    require(git(root, "rev-parse", "HEAD").decode().strip() == SOURCE, "checkout revision moved")
    require(not git(root, "status", "--porcelain", "--untracked-files=all").strip(), "checkout is not clean")
    entries, regular, symlinks = [], 0, 0
    for raw in git(root, "ls-tree", "-rz", SOURCE).split(b"\0"):
        if not raw:
            continue
        metadata, raw_path = raw.split(b"\t", 1)
        mode, kind, object_id = metadata.decode().split()
        relative = raw_path.decode()
        require(kind == "blob", "unsupported Git object " + relative)
        path = root / relative
        if mode == "120000":
            require(path.is_symlink(), "Git symlink not preserved " + relative)
            data = os.readlink(path).encode()
            entry = {"path": relative, "mode": stat.S_IMODE(path.lstat().st_mode),
                     "type": "symlink", "target": data.decode()}
            symlinks += 1
        else:
            require(path.is_file() and not path.is_symlink(), "Git file absent or replaced " + relative)
            data = path.read_bytes()
            require(stat.S_IMODE(path.stat().st_mode) == int(mode, 8) & 0o777,
                    "Git executable mode changed " + relative)
            entry = {"path": relative, "mode": stat.S_IMODE(path.stat().st_mode),
                     "type": "file", "bytes": len(data), "sha256": digest(data)}
            regular += 1
        blob_id = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        require(blob_id == object_id, "worktree differs from pinned Git blob " + relative)
        entries.append(entry)
    entries.sort(key=lambda row: row["path"])
    return {"sha256": digest(canonical(entries)), "files": len(entries),
            "regularFiles": regular, "symlinks": symlinks,
            "gitTree": git(root, "rev-parse", SOURCE + "^{tree}").decode().strip()}


def function_text(text, name):
    node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name)
    return "\n".join(text.splitlines()[node.lineno - 1:node.end_lineno])


def fixtures_from_base(root, output):
    paths = ("scripts/test-wasm.py", "scripts/test-wasm-targets.py", "tests/wasm", "tests/occam",
             "tests/occam-i51", "tests/a68-bootstrap", "tests/smallboard-runtime", "tests/fortran")
    raw = git(root, "archive", BASE, "--", *paths)
    pinned = output / "pinned-fixtures"
    pinned.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        archive.extractall(pinned, filter="data")
    base_script = (pinned / "scripts/test-wasm.py").read_text()
    matrix_script = (pinned / "scripts/test-wasm-targets.py").read_text()
    require((root / "scripts/test-wasm.py").read_text() == base_script, "BASE.cases script changed")
    require(function_text((root / "scripts/test-wasm-targets.py").read_text(), "fixtures")
            == function_text(matrix_script, "fixtures"), "fixtures() changed since delivered base")
    count = 0
    for path in sorted((pinned / "tests").rglob("*")):
        if path.is_file():
            require(path.read_bytes() == (root / path.relative_to(pinned)).read_bytes(),
                    "base fixture file changed: " + str(path))
            count += 1
    # Execute only immutable fixture constructors against the pinned archive.
    # No production validation, comparison or runner helper is imported.
    ns = {"ROOT": pinned, "FIXTURES": pinned / "tests/wasm", "Path": Path,
          "hashlib": hashlib, "sha256": sha, "require": require}
    exec(function_text(base_script, "cases"), ns)
    ns["BASE"] = types.SimpleNamespace(cases=ns["cases"])
    exec(function_text(matrix_script, "fixtures"), ns)
    fixtures = ns["fixtures"]()
    selected = {r["id"]: r for r in fixtures if r["profile"] == "console" and r["language"] in LANGUAGES}
    require(set(selected) == set(ORACLES), "base fixture membership differs")
    for identity, (language, expected) in ORACLES.items():
        require((selected[identity]["language"], selected[identity]["expectedOutput"]) == (language, expected),
                "independent output literal differs: " + identity)
    return fixtures, {"baseRevision": BASE, "fixtureFilesUnchanged": count, "constructorsUnchanged": True,
                      "selectedFixtures": sorted(selected), "pinnedArchiveSha256": digest(raw)}


def normalized_archive(data):
    require(data[:2] == (0o177454).to_bytes(2, "little"), "wrong ACK archive magic")
    result, offset, members = bytearray(data), 2, 0
    while offset < len(data):
        require(offset + 26 <= len(data), "truncated archive header")
        size = int.from_bytes(data[offset + 22:offset + 24], "little") * 65536 + int.from_bytes(data[offset + 24:offset + 26], "little")
        end = offset + 26 + size
        require(end <= len(data), "truncated archive payload")
        result[offset + 14:offset + 20] = b"\0" * 6
        result[offset + 20:offset + 22] = b"\xa4\x01"  # 0644, little endian.
        offset = end + (size & 1 if end < len(data) else 0)
        members += 1
    require(offset == len(data), "archive padding overrun")
    return bytes(result), members


def audit_package(root, source):
    package, staging = root / ".obj/wasm/package", root / ".obj/wasm/native/staging"
    manifest, build = read(package / "manifest.json"), read(root / ".obj/wasm/build-receipt.json")
    files = inventory(package)
    require([r for r in files if r["path"] != "manifest.json"] == manifest["files"], "package inventory mismatch")
    require(manifest["source"]["revision"] == SOURCE and manifest["source"]["dirty"] is False
            and manifest["source"]["changedPaths"] == [], "package source boundary invalid")
    require(manifest["source"]["sourceTreeSha256"] == source["sha256"]
            and manifest["source"]["sourceFileCount"] == source["files"], "package source inventory mismatch")
    require(build["source"] == manifest["source"] and build["manifestSha256"] == sha(package / "manifest.json"), "build receipt source/manifest mismatch")
    archive_path = root / ".obj/wasm/ack-wasm.zip"
    check_info(archive_path, build["archive"], "package ZIP")
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) and set(names) == {r["path"] for r in files}, "ZIP membership differs")
        require(archive.testzip() is None, "ZIP CRC mismatch")
        for name in names:
            require(archive.read(name) == (package / name).read_bytes(), "ZIP bytes differ: " + name)
    staged = inventory(staging, True)
    native = {"ackSha256": sha(staging / "bin/ack"),
              "emuSha256": sha(root / ".obj/wasm/native/plat/cpm/emu/+emu/emu"),
              "toolchainSha256": digest(canonical(staged)), "toolchainFileCount": len(staged)}
    require(native == manifest["native"], "staged compiler inventory differs")
    payloads = read(package / "filesystem.json")["files"]
    require(len(payloads) == manifest["filesystemFileCount"] == len(manifest["filesystemInventory"]), "payload count differs")
    require(len({r["path"] for r in payloads}) == len(payloads), "duplicate payload")
    payload_inventory, archives, members = [], 0, 0
    for row in payloads:
        path = row["path"]
        require(path.startswith("/ack/") and ".." not in Path(path).parts, "unsafe payload path")
        raw = (staging / path.removeprefix("/ack/")).read_bytes()
        decoded = base64.b64decode(row["data"], validate=True)
        if path.endswith(".a"):
            normalized, count = normalized_archive(raw)
            archives, members = archives + 1, members + count
        else:
            normalized = raw
        require(decoded == normalized, "payload differs from normalized staging: " + path)
        payload_inventory.append({"path": path, "bytes": len(decoded), "nativeSha256": digest(raw), "sha256": digest(decoded)})
    require(payload_inventory == manifest["filesystemInventory"], "payload inventory mismatch")
    require(manifest["capabilities"]["targets"] == ["msdos86"]
            and manifest["capabilities"]["languages"] == list(LANGUAGES), "unexpected package scope")
    return manifest, files, staged, {"files": len(files), "manifestSha256": sha(package / "manifest.json"),
        "packageInventorySha256": digest(canonical(files)), "zip": info(archive_path), "payloads": len(payloads),
        "normalizedArchives": archives, "archiveMembers": members, "nativeFiles": len(staged), "native": native}


def audit_matrix(root, host, fixtures, manifest, package_files, staged):
    directory = root / (".obj/dos86-" + host + "-7da0314f")
    report_path = directory / "qualification.json"
    report = read(report_path)
    runner = report["runners"]["msdos86"]
    recorded_root = Path(runner["immutableFiles"]["compiler"]["path"]).parents[5]
    def mapped(value):
        path = Path(value)
        return root / path.relative_to(recorded_root) if path.is_relative_to(recorded_root) else path
    require(report["compilerSource"]["revision"] == SOURCE and report["compilerSource"]["dirty"] is False, host + ": source boundary differs")
    require(report["compilerSource"]["sha256"] == manifest["source"]["sourceTreeSha256"], host + ": source inventory differs")
    require(report["buildManifest"] == manifest, host + ": manifest differs")
    require(report["package"] == {"sha256": digest(canonical(package_files)), "files": package_files}, host + ": package identity differs")
    require(report["nativeToolchain"] == {"sha256": digest(canonical(staged)), "fileCount": len(staged), "files": staged}, host + ": native inventory differs")
    require(report["nativeIdentity"] == manifest["native"], host + ": native identity differs")
    for relative, expected in report["harness"].items():
        require(sha(root / relative) == expected, host + ": harness changed " + relative)
    for group in (runner["immutableFiles"], runner["dependencyFiles"]):
        for label, record in group.items():
            check_info(mapped(record["path"]), record, host + ": dependency " + label)
    require(runner["sourceRevision"] == SOURCE and runner["sha256"] == runner["immutableFiles"]["emulator"]["sha256"], host + ": runner source/emulator mismatch")
    require(read(directory / "dos-runner/preparation.json") == runner, host + ": preparation differs")
    require(runner["compileLauncher"]["exitCode"] == 0 and runner["compileLauncher"]["timedOut"] is False, host + ": launcher compilation failed")
    check_info(directory / "cases.json", report["hostedCaseInput"], host + ": cases input")
    cases = read(directory / "cases.json")
    require(cases["fixtures"] == fixtures, host + ": input fixtures differ from pinned base")
    encoded = [{**{k: v for k, v in row.items() if k != "files"},
        "files": {name: digest(value.encode()) for name, value in row["files"].items()}} for row in fixtures]
    require(report["fixtures"] == encoded, host + ": fixture receipt differs")
    expected = {("msdos86", language, name, opt) for name, (language, _) in ORACLES.items() for opt in (0, 1)}
    def key(row):
        return row["target"], row["language"], row["id"], row["optimize"]
    def exact_rows(rows, label):
        require(len(rows) == 24 and {key(r) for r in rows} == expected, host + ": " + label + " membership differs")
        return {key(row): row for row in rows}
    exact_rows(cases["cells"], "requested cells")
    require(report["requestedTargets"] == ["msdos86"] and report["expectedCells"] == 24
            and report["requiredDos86Executions"] == 24, host + ": required scope differs")
    require(set(report["engines"]) == {host} and report["requestedHosts"] == [host], host + ": host scope differs")
    native_rows = exact_rows(report["nativeCells"], "native")
    hosted_rows = exact_rows(report["engines"][host]["cells"], "hosted")
    raw_host = read(directory / (host + "-raw.json"))
    raw_rows = exact_rows(raw_host["cells"], "raw hosted")
    require(raw_host["engine"] == report["engines"][host]["engine"], host + ": engine identity differs")
    if host == "node":
        process = read(directory / "node-process.json")
        require(process["exitCode"] == 0 and process["timedOut"] is False, "Node process failed")
    else:
        observation = read(directory / (host + "-observation.json"))
        require(observation == raw_host["observation"] == report["engines"][host]["observation"], host + ": observation mismatch")
        require(observation["externalRequests"] == [] and observation["pageErrors"] == [], host + ": browser errors/requests")
        require(observation["workers"] and raw_host["mainThreadTimerTicks"] > 0, host + ": missing worker/timer observations")
    selected = {row["id"]: row for row in fixtures}
    retained, checked = [], []
    for group, rows in (("native", native_rows), (host, hosted_rows)):
        for identity in sorted(expected):
            row = rows[identity]
            target, language, fixture_id, opt = identity
            expected_output = ORACLES[fixture_id][1].encode()
            case_dir = directory / group / target / (fixture_id + "-O" + str(opt))
            artifact = case_dir / "program.com"
            require(row["artifact"]["path"] == artifact.relative_to(directory).as_posix(), host + ": artifact path differs")
            check_info(artifact, row["artifact"], host + ": emitted artifact")
            retained.append(info(artifact, artifact.relative_to(directory).as_posix()))
            program = artifact.read_bytes()
            if group == "native":
                compiled = row["compile"]
                require(compiled["exitCode"] == 0 and compiled["timedOut"] is False, host + ": native compile failed")
                command = [runner["immutableFiles"]["compiler"]["path"], "-mmsdos86", "-O" + str(opt), "-o", "program.com", *selected[fixture_id]["entrypoints"]]
                require(compiled["command"] == command, host + ": native command differs")
                for name, content in selected[fixture_id]["files"].items():
                    require((case_dir / name).read_bytes() == content.encode(), host + ": native fixture differs")
            else:
                raw_row = raw_rows[identity]
                require(base64.b64decode(raw_row["artifactBase64"], validate=True) == program, host + ": raw compilation bytes differ")
                require(raw_row["stages"] == row["stages"] and row["stages"]
                        and all(stage["exitCode"] == 0 for stage in row["stages"]), host + ": compiler stage failed/mutated")
                native_program = (directory / native_rows[identity]["artifact"]["path"]).read_bytes()
                require(native_program == program, host + ": native/host bytes differ")
                require(row["byteComparison"]["nativeSha256"] == digest(native_program), host + ": comparison hash differs")
            execution = row["execution"]
            exdir = case_dir / "dos-execution"
            require(read(exdir / "execution.json") == execution, host + ": execution snapshot differs")
            require(mapped(execution["artifact"]["path"]) == artifact, host + ": executed artifact path differs")
            check_info(artifact, execution["artifact"], host + ": executed original")
            require((exdir / "TEST.COM").read_bytes() == program, host + ": copied TEST.COM differs")
            for name, record in execution["inputFiles"].items():
                require(mapped(record["path"]) == exdir / name, host + ": copied path differs")
                check_info(exdir / name, record, host + ": copied input")
            require((exdir / "RUNNER.COM").read_bytes() == mapped(runner["immutableFiles"]["launcher"]["path"]).read_bytes(), host + ": launcher differs")
            require((exdir / "dosbox.conf").read_bytes() == runner["configuration"].encode(), host + ": configuration differs")
            require((exdir / "RUN.BAT").read_bytes() == b"@echo off\r\nRUNNER.COM\r\nexit\r\n", host + ": batch differs")
            files = [p for p in exdir.iterdir() if p.is_file()]
            require(len({p.name.upper() for p in files}) == len(files), host + ": ambiguous filenames")
            require({p.name for p in files} == set(execution["files"]) | {"execution.json"}, host + ": evidence membership differs")
            for name, record in execution["files"].items():
                check_info(exdir / name, record, host + ": retained execution")
            status, stdout, stderr = [(exdir / name).read_bytes() for name in ("RESULT.BIN", "STDOUT.TXT", "STDERR.TXT")]
            require(status == b"\0\0" and stderr == b"" and stdout.replace(b"\r\n", b"\n") == expected_output,
                    host + ": actual DOS result/output failed " + str(identity))
            require(execution["dosResultHex"] == status.hex() and execution["stdoutHex"] == stdout.hex()
                    and execution["stderrHex"] == stderr.hex(), host + ": guest receipt differs")
            require(execution["expectedOutput"] == expected_output.decode() and execution["normalization"] == "CRLF to LF only", host + ": wrong oracle")
            process = read(exdir / "host-process.json")
            require(process == execution["runnerProcess"] and process["exitCode"] == 0
                    and process["timedOut"] is False and not process.get("error"), host + ": host failed/mutated")
            require(execution["exitCode"] == 0 and execution["timedOut"] is False, host + ": host result differs")
            require(process["timeoutSeconds"] == execution["timeoutSeconds"] == report["timeoutSeconds"] > 0, host + ": timeout differs")
            recorded_exdir = Path(execution["inputFiles"]["TEST.COM"]["path"]).parent
            command = [runner["command"][0], "-fastlaunch", "-conf", str(recorded_exdir / "dosbox.conf"),
                       "-c", 'mount c "' + str(recorded_exdir) + '"', "-c", "c:", "-c", "RUN.BAT"]
            require(execution["command"] == process["command"] == command, host + ": DOS invocation differs")
            for stream in ("stdout", "stderr"):
                require((exdir / ("host-" + stream + ".bin")).read_bytes().hex() == process[stream + "Hex"], host + ": host stream differs")
            checked.append({"host": group, "target": target, "language": language, "fixture": fixture_id,
                "optimize": opt, "artifactSha256": digest(program), "artifactBytes": len(program),
                "stdoutHex": stdout.hex(), "dosResultHex": status.hex()})
    require(report["retainedArtifacts"] == {"fileCount": 48, "sha256": digest(canonical(sorted(retained, key=lambda r: r["path"])))},
            host + ": retained inventory differs")
    return {"host": host, "report": info(report_path), "engine": raw_host["engine"], "nativeExecutions": 24,
            "hostedExecutions": 24, "byteComparisons": 24,
            "verifiedDependencyFiles": len(runner["immutableFiles"]) + len(runner["dependencyFiles"]), "cells": checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    output = (args.output or root / ".obj/dos86-audit").resolve()
    output.mkdir(parents=True, exist_ok=True)
    result = {"schemaVersion": 1, "status": "running", "sourceRevision": SOURCE, "baseRevision": BASE,
              "scope": "Independent retained-byte audit of local msdos86-only Node, Firefox and WebKit results; no executions rerun",
              "limitations": ["Native observations repeat once per host report; counts are not distinct programs.",
                              "No local Chromium, broad 592-cell matrix, hardware, language-wide conformance or cross-host build reproducibility claim.",
                              "Replay requires retained package, staging, matrix files and identified host dependencies."],
              "verifierSha256": sha(Path(__file__)), "matrices": []}
    try:
        source = source_inventory(root)
        result["source"] = source
        fixtures, fixture_review = fixtures_from_base(root, output)
        result["fixtures"] = fixture_review
        manifest, files, staged, package = audit_package(root, source)
        result["package"] = package
        for host in HOSTS:
            result["matrices"].append(audit_matrix(root, host, fixtures, manifest, files, staged))
        result["totals"] = {"nativeExecutionObservations": 72, "hostedExecutionObservations": 72,
                            "executionObservations": 144, "hostedNativeByteComparisons": 72,
                            "distinctCellIdentitiesPerHost": 24, "emittedArtifactFiles": 144, "copiedTestComFiles": 144}
        result["status"] = "passed"
    except Exception as error:
        result["status"], result["error"] = "failed", str(error)
        raise
    finally:
        (output / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps({k: v for k, v in result.items() if k != "matrices"}, indent=2))


if __name__ == "__main__":
    main()
