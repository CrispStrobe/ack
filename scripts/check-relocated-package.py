#!/usr/bin/env python3
"""Qualify an extracted Linux or macOS compiler with staging hidden.

Linux runs linux386/linux68k images and links msdos86/cpm. macOS runs
em22/em44 with the packaged interpreter. Both check the extracted driver.
"""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile

import linux_runtime


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def installation_identity(directory):
    files = []
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory).as_posix()
        if path.is_symlink():
            files.append([relative, "symlink", os.readlink(path)])
        elif path.is_file():
            files.append([relative, path.stat().st_mode & 0o777, digest(path)])
    encoded = json.dumps(files, separators=(",", ":")).encode()
    return {"fileCount": len(files), "sha256": hashlib.sha256(encoded).hexdigest()}


@contextmanager
def hidden_staging(staging, record):
    """Temporarily remove the old installation path, restoring it on failure too."""
    hidden = staging.with_name(staging.name + ".relocation-hidden")
    if hidden.exists():
        raise RuntimeError("refusing to replace an existing directory: " + str(hidden))
    staging.rename(hidden)
    record["stagingHidden"] = True
    try:
        yield
    finally:
        hidden.rename(staging)
        record["stagingRestored"] = (staging / "bin/ack").is_file() and not hidden.exists()
        if not record["stagingRestored"]:
            raise RuntimeError("original staging directory was not restored")


def source_identity():
    def git(*arguments):
        return subprocess.check_output(["git", "-C", str(ROOT), *arguments],
                                       text=True, timeout=30).strip()
    changed = git("status", "--porcelain", "--untracked-files=all", "--", ".",
                  ":(top,exclude)ack-setup.exe")
    if changed:
        raise RuntimeError("source checkout is dirty; qualification requires committed fixtures and checker:\n" + changed)
    return git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")


def run(command, cwd, env, log, timeout):
    command = list(map(str, command))
    process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, start_new_session=True)
    def stop():
        # ack starts compiler stages: killing only the driver can leave children
        # writing files or keeping captured pipes open past the timeout.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        return process.communicate(timeout=5)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        record = {"command": command, "returncode": process.returncode,
                  "stdout": stdout, "stderr": stderr,
                  "timeoutSeconds": timeout, "timedOut": False}
    except subprocess.TimeoutExpired:
        stdout, stderr = stop()
        record = {"command": command, "returncode": None,
                  "stdout": stdout, "stderr": stderr,
                  "timeoutSeconds": timeout, "timedOut": True}
    except BaseException as error:
        stdout, stderr = stop()
        log.write_text(json.dumps({"command": command, "returncode": process.returncode,
                                   "stdout": stdout, "stderr": stderr,
                                   "interrupted": str(error)}, indent=2) + "\n")
        raise
    log.write_text(json.dumps(record, indent=2) + "\n")
    return record


def check_host(host):
    actual = platform.system().lower() + "-" + platform.machine().lower()
    if host not in ("linux-x86_64", "darwin-x86_64", "darwin-arm64") or host != actual:
        raise RuntimeError(f"expected a native Linux x86-64 or macOS archive for {actual}, got {host}")


def check_driver(installation, work, env, output, manifest):
    header = (ROOT / "util/ack/version.h").read_text(encoding="ascii")
    versions = re.findall(r'^#define ACK_VERSION "([^"\n]+)"$', header, re.MULTILINE)
    if len(versions) != 1:
        raise RuntimeError("expected one ACK_VERSION in util/ack/version.h")
    version = versions[0]
    if manifest["version"].startswith("v") and manifest["version"] != "v" + version:
        raise RuntimeError("release tag differs from ACK_VERSION")
    driver = installation / "bin/ack"
    if manifest["host"].startswith("darwin-"):
        # An arm64 runner may also be able to launch an Intel-only binary.
        arch = manifest["host"].removeprefix("darwin-")
        probe = run(["lipo", driver, "-verify_arch", arch], work, env,
                    output / "driver-architecture.json", 30)
        if probe["returncode"] != 0:
            raise RuntimeError("extracted driver lacks the requested macOS architecture: " + arch)
    result = run([driver, "--version"], work, env, output / "driver-version.json", 30)
    expected = f"ack (Amsterdam Compiler Kit, CrispStrobe fork) {version}\n"
    if result["returncode"] != 0 or result["stderr"] or result["stdout"] != expected:
        raise RuntimeError("extracted ack --version failed or differs from ACK_VERSION")
    return {"version": version, "host": manifest["host"], "sha256": digest(driver),
            "stdout": result["stdout"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--staging", required=True, type=Path,
                        help="original staging directory to hide during the test")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/package-check")
    parser.add_argument("--work-parent", type=Path,
                        help="optional parent for extraction; must be outside the checkout")
    parser.add_argument("--osxarm64-preview", action="store_true",
                        help="run the native W5 console suite instead of the release smoke matrix")
    args = parser.parse_args()
    staging = args.staging.resolve()
    if not (staging / "bin/ack").is_file():
        parser.error("--staging must contain the original compiler installation")
    parent = args.work_parent.resolve() if args.work_parent else None
    if parent and (parent == ROOT or ROOT in parent.parents):
        parser.error("--work-parent must be outside the source checkout")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    # An early validation error must not leave a prior successful receipt.
    (output / "summary.json").unlink(missing_ok=True)
    manifest_path = args.manifest.resolve()
    manifest = json.loads(manifest_path.read_text())
    # A package is qualified on the host it was built for and with the runners
    # that host has.  The Linux archive is checked down to native Linux ELF
    # images under qemu; a macOS archive is checked with the packaged EM
    # interpreter, which is the target every host package carries.
    host = manifest["host"]
    check_host(host)
    if args.osxarm64_preview and host != "darwin-arm64":
        parser.error("--osxarm64-preview requires a darwin-arm64 package and an Apple Silicon host")
    is_darwin = host.startswith("darwin-")
    artifact = manifest["artifact"]
    if Path(artifact["filename"]).name != artifact["filename"]:
        raise RuntimeError("artifact filename is not a basename")
    archive = manifest_path.parent / artifact["filename"]
    if archive.stat().st_size != artifact["bytes"] or digest(archive) != artifact["sha256"]:
        raise RuntimeError("archive does not match its manifest")
    revision, source_tree = source_identity()
    if (manifest["revision"], manifest["sourceTree"]) != (revision, source_tree):
        raise RuntimeError("package identity differs from the fixtures/checker checkout")
    if is_darwin:
        targets = () if args.osxarm64_preview else ("em22", "em44")
        runners = {}
    else:
        targets = ("linux386", "linux68k", "msdos86", "cpm")
        runners = {"linux386": shutil.which("qemu-i386"), "linux68k": shutil.which("qemu-m68k")}
        if not all(runners.values()):
            parser.error("qemu-i386 and qemu-m68k are required")
    workspace = Path(tempfile.mkdtemp(prefix="ack-relocation-", dir=parent)).resolve()
    if workspace == ROOT or ROOT in workspace.parents:
        shutil.rmtree(workspace)
        parser.error("temporary directory must be outside the source checkout; use --work-parent")
    record = {"schemaVersion": 1, "revision": revision, "sourceTree": source_tree,
              "archiveSha256": artifact["sha256"], "manifestSha256": digest(manifest_path),
              "host": platform.platform(), "workspace": str(workspace),
              "stagingHidden": False, "stagingRestored": False,
              "checks": [], "success": False}
    def terminate(signum, frame):
        raise RuntimeError("relocation check terminated by signal " + str(signum))
    old_handler = signal.signal(signal.SIGTERM, terminate)
    try:
        with tarfile.open(archive) as package:
            package.extractall(workspace, filter="data")
        installation = workspace / "ack"
        embedded = json.loads((installation / "SOURCE.json").read_text())
        for key in ("revision", "sourceTree", "host", "version"):
            if embedded[key] != manifest[key]:
                raise RuntimeError("embedded source identity mismatch: " + key)
        for notice in ("Copyright", "SOURCE.txt"):
            if not (installation / "share/doc/ack" / notice).is_file():
                raise RuntimeError("missing package notice: " + notice)
        record["compilerInstallation"] = installation_identity(installation)
        work = workspace / "work"
        work.mkdir()
        temporary = workspace / "temporary"
        temporary.mkdir()
        env = dict(os.environ, ACKDIR=str(installation), TMPDIR=str(temporary))
        record["environment"] = {key: env[key] for key in ("ACKDIR", "TMPDIR")}
        if is_darwin and not args.osxarm64_preview:
            # The packaged interpreter is the runner for its own EM targets.
            interpreter = installation / "lib" / "ack" / "em_int"
            if not interpreter.is_file():
                raise RuntimeError("the package has no lib/ack/em_int")
            runners = {"em22": str(interpreter), "em44": str(interpreter)}
        record["runners"] = {}
        for name, executable in runners.items():
            if is_darwin:
                # em_int has no --version; its identity is the packaged file.
                record["runners"][name] = {"version": "packaged EM interpreter",
                                           "executable": executable,
                                           "sha256": digest(Path(executable))}
                continue
            version = run([executable, "--version"], work, env,
                          output / (name + "-version.json"), 30)
            if version["returncode"] != 0:
                raise RuntimeError("cannot identify runner " + name)
            record["runners"][name] = {"version": version["stdout"].splitlines()[0],
                                       "executable": executable, "sha256": digest(Path(executable))}
        sources = {}
        for suffix in (() if args.osxarm64_preview else ("c", "p", "mod", "bas")):
            source = work / ("smoke." + suffix)
            shutil.copyfile(ROOT / "examples/brickwright" / source.name, source)
            sources[suffix] = {"path": str(source), "sha256": digest(source)}
        record["sources"] = sources
        with hidden_staging(staging, record):
            if not is_darwin:
                runtime = linux_runtime.inventory(installation)
                if runtime != manifest.get("linuxRuntime") or runtime != embedded.get("linuxRuntime"):
                    raise RuntimeError("extracted Linux runtime differs from the package manifests")
                probe = run([installation / linux_runtime.CHECKER], work, env,
                            output / "linux-runtime.json", 60)
                if probe["returncode"] != 0:
                    raise RuntimeError("Linux SDK runtime check failed: " + probe["stderr"])
                record["linuxRuntime"] = runtime
                print(probe["stdout"].rstrip(), flush=True)
            record["driver"] = check_driver(installation, work, env, output, manifest)
            print(f"{host} extracted {record['driver']['stdout'].rstrip()}", flush=True)
            if args.osxarm64_preview:
                suite = ROOT / "tests/wide-model/w5/test-console-macos.py"
                record["previewSuites"] = []
                for name, flags in (("default", []), ("optimized", ["--optimize"])):
                    log = output / ("osxarm64-" + name + ".json")
                    result = run([sys.executable, suite, "--installed", "--staging", installation,
                                  "--work", work / name, *flags], work, env, log, 300)
                    record["previewSuites"].append({"mode": name, "log": log.name,
                                                    "success": result["returncode"] == 0})
                    if result["returncode"] != 0:
                        raise RuntimeError("relocated osxarm64 suite failed: " + str(log))
                    print("PASS: relocated osxarm64 " + name + " console suite", flush=True)
            for target in targets:
                for optimization, flags in (("default", []), ("O6", ["-O6"])):
                    for suffix in sources:
                        name = target + "-" + suffix + "-" + optimization
                        binary = work / name
                        language_flags = ["-ansi"] if suffix == "c" else []
                        command = [installation / "bin/ack", "-m" + target]
                        command += language_flags + flags + ["-o", binary, sources[suffix]["path"]]
                        compiled = run(command, work, env, output / (name + "-compile.json"), 60)
                        check = {"platform": target, "languageSuffix": suffix,
                                 "optimization": flags, "stage": "compilation-attempted",
                                 "compileReturncode": compiled["returncode"], "success": False}
                        record["checks"].append(check)
                        if (compiled["returncode"] != 0 or not binary.is_file() or
                                binary.stat().st_size == 0):
                            raise RuntimeError("relocated compilation failed: " + name)
                        check["stage"] = "linked"
                        check["binarySha256"] = digest(binary)
                        check["binaryPath"] = str(binary)
                        if target in runners:
                            executed = run([runners[target], binary], work, env,
                                           output / (name + "-execute.json"), 30)
                            check.update(stage="executed-output-checked",
                                         executionReturncode=executed["returncode"],
                                         expectedStdout="ACK smoke ok\n",
                                         actualStdout=executed["stdout"],
                                         actualStderr=executed["stderr"])
                            if (executed["returncode"] != 0 or
                                    executed["stdout"] != "ACK smoke ok\n" or executed["stderr"]):
                                raise RuntimeError("relocated execution failed: " + name)
                        check["success"] = True
                        print("PASS: relocated " + name + " (" + check["stage"] + ")", flush=True)
        # A changed fixture, package, runner or source tree must not leave a
        # falsely verified qualification record after the final execution.
        if source_identity() != (revision, source_tree):
            raise RuntimeError("source identity changed during relocation checks")
        if (digest(archive) != artifact["sha256"] or
                digest(manifest_path) != record["manifestSha256"]):
            raise RuntimeError("package or manifest changed during relocation checks")
        for suffix, source in sources.items():
            if (digest(Path(source["path"])) != source["sha256"] or
                    digest(ROOT / "examples/brickwright" / ("smoke." + suffix)) != source["sha256"]):
                raise RuntimeError("source fixture changed during relocation checks")
        for runner in record["runners"].values():
            if digest(Path(runner["executable"])) != runner["sha256"]:
                raise RuntimeError("runner changed during relocation checks")
        if installation_identity(installation) != record["compilerInstallation"]:
            raise RuntimeError("extracted compiler installation changed during relocation checks")
        for check in record["checks"]:
            if digest(Path(check["binaryPath"])) != check["binarySha256"]:
                raise RuntimeError("compiled binary changed during relocation checks")
        record["success"] = True
    except Exception as error:
        record["error"] = str(error)
        print("Preserved failed relocation workspace: " + str(workspace), flush=True)
        raise
    finally:
        signal.signal(signal.SIGTERM, old_handler)
        (output / "summary.json").write_text(json.dumps(record, indent=2) + "\n")
        if record["success"]:
            shutil.rmtree(workspace)
    if args.osxarm64_preview:
        print("Apple Silicon preview: both suites passed; original staging hidden and restored.")
        return
    linked = len(record["checks"])
    executed = sum(check["stage"] == "executed-output-checked" for check in record["checks"])
    print("Relocation: " + str(linked) + " linked programs; " + str(executed) +
          " output-checked executions; original staging hidden.")


if __name__ == "__main__":
    main()
