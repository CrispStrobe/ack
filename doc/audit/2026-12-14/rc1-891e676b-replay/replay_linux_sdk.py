#!/usr/bin/env python3
"""Replay the six post-31da8062 increments with an extracted Linux SDK.

No compiler build, network request, tag operation or CI-success claim occurs.
The caller supplies an original, separately authenticated package manifest and
archive. This helper verifies their identity and the complete extracted SDK,
then executes the existing source-bound regressions without predecessor tools.
"""

import argparse
from collections import Counter
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import runpy
import signal
import stat
import subprocess
import sys
import tarfile


REVISION = "891e676b8a97a133aae49a0d0fa030cb2c0bb7a4"
TREE = "06c3fa36e86f3a44ef155035c48090ca208c4cd8"
EXCLUDED = (".obj", ".ninja_log", "compile_commands.json", "bdos.img")
SUITES = {
    "em64-cui": (804, 792),
    "em64-ciu": (693, 681),
    "em64-integer-float": (936, 936),
    "em-float-convert": (816, 816),
    "em-float-int": (1191, 1191),
}
VERIFIERS = {
    "em64-ciu": "doc/audit/2026-12-13/verify-em64-ciu-installed-corrected-oracles.py",
    "em64-integer-float": "doc/audit/2026-12-14/verify-em64-integer-float-native.py",
    "em-float-convert": "doc/audit/2026-12-14/verify-em-cff-native.py",
    "em-float-int": "doc/audit/2026-12-14/verify-em-float-int-native.py",
}
TOOL_PATHS = ("bin/ack", "bin/apelod") + tuple("lib/ack/" + name for name in (
    "em_encode", "em_decode", "em_opt", "em_opt2", "em_ass", "em_int",
    "em_cemcom.ansi", "cpp.ansi"))


def require(value, message):
    if not value:
        raise ValueError(message)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(data)
    return result.hexdigest()


def canonical(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def load(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def compressed(path, value):
    path.write_bytes(gzip.compress((json.dumps(value, indent=2) + "\n").encode(), mtime=0))


def file_record(path):
    return {"bytes": path.stat().st_size, "sha256": digest(path)}


def omit_cores(root):
    """Record identity, then remove only interpreter cores made by this run."""
    result = []
    for path in sorted(root.rglob("int.core")):
        require(path.is_file() and not path.is_symlink(), "unexpected core-file type")
        result.append({"path": path.relative_to(root).as_posix(), **file_record(path)})
        path.unlink()
    return result


def run_command(argv, cwd, env, output, label, timeout=600):
    """Preserve unmodified stdout/stderr even for a failed or timed-out step."""
    logs = output / "commands"
    logs.mkdir(exist_ok=True)
    require(label and all(c.isalnum() or c in "-_." for c in label), "command label")
    out, err, receipt = (logs / (label + suffix) for suffix in
                         (".stdout.bin", ".stderr.bin", ".json"))
    require(not any(p.exists() for p in (out, err, receipt)), "command receipt already exists")
    record = {"command": [str(a) for a in argv], "cwd": str(cwd),
              "environmentOverrides": {k: env[k] for k in
                  ("ACKDIR", "AB_SANDBOX", "TMPDIR", "TMP", "PYTHONDONTWRITEBYTECODE", "LC_ALL")},
              "startedAt": now(), "status": "running", "timeoutSeconds": timeout}
    write(receipt, record)
    try:
        with out.open("wb") as stdout, err.open("wb") as stderr:
            process = subprocess.Popen(record["command"], cwd=cwd, env=env,
                                       stdin=subprocess.DEVNULL, stdout=stdout,
                                       stderr=stderr, start_new_session=True)
            try:
                process.wait(timeout=timeout)
                record["timedOut"] = False
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                record["timedOut"] = True
            record.update(returncode=process.returncode, status="completed")
    except Exception as error:
        record.update(status="failed-to-execute", error=str(error))
        raise
    finally:
        record["completedAt"] = now()
        record["stdout"] = {"path": out.relative_to(output).as_posix(), **file_record(out)}
        record["stderr"] = {"path": err.relative_to(output).as_posix(), **file_record(err)}
        record["coreOmissions"] = omit_cores(output)
        write(receipt, record)
    return record


def source_record(repo, revision, tree):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()
    require(git("rev-parse", "HEAD") == revision, "wrong source revision")
    require(git("rev-parse", "HEAD^{tree}") == tree, "wrong source tree")
    require(not git("status", "--porcelain", "--untracked-files=all"), "source checkout is not clean")
    module = runpy.run_path(str(repo / "scripts/brickwright_provenance.py"))
    result = module["source_metadata"](repo, excluded_paths=EXCLUDED)
    require(result["repository"] == "https://github.com/CrispStrobe/ack"
            and result["revision"] == revision and not result["dirty"]
            and not result["changedPaths"], "source inventory identity")
    # This function independently inventories Git blobs, not the working files.
    verifier = runpy.run_path(str(repo / VERIFIERS["em-float-int"]))
    old_cwd = Path.cwd()
    try:
        os.chdir(repo)
        expected, count = verifier["inventory"](revision)
    finally:
        os.chdir(old_cwd)
    require(result["sha256"] == expected and len(result["files"]) == count,
            "working files differ from the selected complete Git tree")
    return result


def package_inventory(repo, sdk, manifest_path, revision, tree):
    verifier = runpy.run_path(str(repo / "scripts/verify-native-package.py"))
    identity = verifier["verify"](manifest_path, revision, "linux-x86_64")
    manifest = load(manifest_path)
    require(manifest["sourceTree"] == tree and manifest["version"] == revision,
            "not the selected rehearsal package")
    commit_time = subprocess.check_output(
        ["git", "-C", str(repo), "show", "-s", "--format=%cI", revision], text=True).strip()
    require(manifest["sourceCommitTime"] == commit_time, "package commit time")
    require(load(sdk / "SOURCE.json") == {k: v for k, v in manifest.items() if k != "artifact"},
            "extracted SDK SOURCE.json differs from the original manifest")
    archive_path = manifest_path.parent / identity["artifact"]
    expected = {}
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            require(path.parts and path.parts[0] == "ack" and not path.is_absolute()
                    and ".." not in path.parts and "\\" not in member.name, "unsafe package member")
            name = path.relative_to("ack").as_posix()
            require(name not in expected, "duplicate package member: " + name)
            item = {"mode": member.mode & 0o777}
            if member.issym():
                item.update(type="symlink", target=member.linkname)
                require(not PurePosixPath(member.linkname).is_absolute()
                        and (sdk / name).parent.joinpath(member.linkname).resolve().is_relative_to(sdk),
                        "package symlink escapes the installation")
            elif member.isfile():
                with archive.extractfile(member) as stream:
                    item.update(type="file", bytes=member.size, sha256=sha(stream.read()))
            else:
                require(member.isdir(), "unsupported package member type")
                item.update(type="directory")
            expected[name] = item
    actual = {}
    for path in [sdk, *sorted(sdk.rglob("*"))]:
        name = path.relative_to(sdk).as_posix()
        item = {"mode": stat.S_IMODE(path.lstat().st_mode)}
        if path.is_symlink():
            item.update(type="symlink", target=os.readlink(path))
        elif path.is_file():
            item.update(type="file", **file_record(path))
        else:
            require(path.is_dir(), "unsupported installed filesystem object")
            item.update(type="directory")
        actual[name] = item
    require(actual == expected, "extracted SDK files, modes, links or directories differ from its archive")
    files = [([name, "symlink", item["target"]] if item["type"] == "symlink"
              else [name, item["mode"], item["sha256"]])
             for name, item in sorted(actual.items()) if item["type"] != "directory"]
    require(len(files) == 928, "unexpected installed file/link count")
    return manifest, {"identity": identity, "manifestSha256": digest(manifest_path),
                      "embeddedSourceSha256": digest(sdk / "SOURCE.json"),
                      "installation": {"fileCount": len(files),
                          "sha256": sha(json.dumps(files, separators=(",", ":")).encode())},
                      "entries": actual}


def verify_common(name, path, source, sdk, tools):
    report = load(path)
    count, runtime = SUITES[name]
    require(report["schemaVersion"] == 1 and report["status"] == "passed", name + " report failed")
    require(report["sourceCheckout"] == report["sourceAtEnd"] == source, name + " source identity")
    fixtures, checks, cases = [{x["name"]: x for x in report[key]}
                               for key in ("fixtures", "checks", "runtimeCases")]
    require(len(fixtures) == len(report["fixtures"]) == len(checks) == len(report["checks"]) == count
            and len(cases) == len(report["runtimeCases"]) == runtime,
            name + " incomplete or duplicate coverage")
    require(fixtures.keys() == checks.keys() and set(cases) <= set(fixtures), name + " result binding")
    required_tools = {"em_encode", "em_opt", "em_opt2", "em_ass", "em_int"}
    if name not in ("em64-cui", "em64-ciu"):
        required_tools.add("em_decode")
    require(Counter(Path(p).name for p in report["tools"]) == dict.fromkeys(required_tools, 1),
            name + " unexpected tools/predecessor")
    for raw, checksum in report["tools"].items():
        tool = "lib/ack/" + Path(raw).name
        require(Path(raw).resolve() == (sdk / tool).resolve() and checksum == tools[tool],
                name + " tool not from the verified SDK")
    for key, fixture in fixtures.items():
        check = checks[key]
        require(check["pass"] is True and not check["stdoutHex"], name + " failed check " + key)
        model = key.split("-", 1)[0]
        require(model in ("em22", "em24", "em44")
                and fixture["route"] in ("plain", "em_opt", "em_opt2"), "unknown model/route")
        for field in ("source", "compact", "image"):
            filename = fixture[field]
            require(Path(filename).name == filename and filename not in (".", ".."), "fixture path")
            require(digest(path.parent / filename) == fixture[field + "Sha256"], "fixture hash " + filename)
        image = (path.parent / fixture["image"]).read_bytes()
        require(image[:2] == b"\xad\x0e" and image[8:12] == bytes((int(model[2]), 0, int(model[3]), 0))
                and bool(int.from_bytes(image[2:4], "little") & 1) == fixture["checked"], "image model/TEST bit")
        if key in cases:
            case = cases[key]
            require(case["image"] == fixture["image"] and case["imageSha256"] == fixture["imageSha256"]
                    and case["model"] == model and check["status"] == case["expectStatus"]
                    and check["stdoutHex"] == case["expectStdoutHex"], "runtime result " + key)
            require(not check["stderr"] if case["expectStderrEmpty"] else
                    case["expectStderrIncludes"] in check["stderr"], "runtime diagnostic " + key)
        else:
            warning = check["expectedFraWarning"]
            require("-fra-" in key and type(warning) is bool and check["status"] == 0
                    and not check["stderr"] and
                    ("Returned function result may be garbled" in check["messages"]) == warning,
                    "unclassified non-public FRA fixture")
    return report


def verify_cui_oracles(report):
    """Decode the reported input/output bytes independently of the generator."""
    rows = 0
    for group, records in report["oracles"].items():
        word = 4 if group.startswith("em44-") else 2
        for row in records:
            src, dst = row["sourceSize"], row["destSize"]
            require(src in (word, 4, 8) and dst in (word, 4, 8), "CUI oracle widths")
            source, expected = bytes.fromhex(row["operandHex"]), bytes.fromhex(row["expectedHex"])
            require(len(source) == src and len(expected) == dst, "CUI oracle byte widths")
            value = int.from_bytes(source, "little", signed=False)
            octets = bytes(source[i] if i < src else 0 for i in range(dst))
            require(value == int(row["operand"]) and expected == octets
                    and int.from_bytes(octets, "little", signed=True) == int(row["result"])
                    and row["overflow"] is (value >= 1 << (8 * dst - 1)), "CUI byte oracle")
            rows += 1
    require(rows == 1347, "CUI oracle coverage")
    return {"status": "passed", "rawOracleRows": rows,
            "scope": "Independent source/result byte decoding and signed-limit check; generic fixture/result validation is separate."}


def compare_reference(current, reference_path):
    previous = load(reference_path)
    require(previous["status"] == "passed" and previous["sourceCheckout"] == previous["sourceAtEnd"],
            "reference report is failed/unstable")
    for field in ("fixtures", "runtimeCases"):
        old = [x for x in previous[field] if not x.get("oldOptimizer", False)]
        require({x["name"]: x for x in current[field]} == {x["name"]: x for x in old},
                "reference disagreement: " + field)
    for field in ("oracles", "oracleAnchors"):
        require(current.get(field) == previous.get(field), "reference disagreement: " + field)
    names = {x["name"] for x in current["fixtures"]}
    def observations(report):
        return {x["name"]: {k: x.get(k) for k in
                ("pass", "status", "stdoutHex", "expectedFraWarning", "observed")}
                | {"fraWarning": "Returned function result may be garbled" in x["messages"],
                   "floatWarning": "Local float expected" in x["messages"]}
                for x in report["checks"] if x["name"] in names}
    require(observations(current) == observations(previous), "reference runtime observations disagree")
    return {"path": str(reference_path), "sha256": digest(reference_path),
            "originalSource": previous["sourceCheckout"], "currentFixtures": len(names),
            "scope": "Semantic and byte agreement with historical evidence; historical source/package identity is not reassigned."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--sdk", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--tree", default=TREE)
    parser.add_argument("--reference", action="append", default=[], metavar="SUITE=REPORT.json")
    parser.add_argument("--with-c-frontend", action="store_true", help="freshly compile and execute the retained 126 CFI/CFU C controls")
    parser.add_argument("--suite-timeout", type=int, default=600)
    args = parser.parse_args()
    repo, sdk, manifest_path, output = (p.resolve() for p in (args.repo, args.sdk, args.manifest, args.output))
    require(platform.system() == "Linux" and platform.machine() in ("x86_64", "AMD64"), "requires Linux x86_64")
    require(not output.exists() and not output.is_relative_to(repo) and not output.is_relative_to(sdk)
            and not repo.is_relative_to(output) and not sdk.is_relative_to(output), "fresh output must be separate from source and SDK")
    require(args.suite_timeout > 0, "invalid timeout")
    references = {}
    for raw in args.reference:
        name, separator, path = raw.partition("=")
        require(separator and name in SUITES and name not in references, "invalid/duplicate reference")
        references[name] = Path(path).resolve()
    output.mkdir(parents=True)
    (output / "tmp").mkdir()
    # Avoid native host crash dumps; EM's own int.core is handled explicitly.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.dont_write_bytecode = True
    env = dict(os.environ, ACKDIR=str(sdk), AB_SANDBOX="no", TMPDIR=str(output / "tmp"),
               TMP=str(output / "tmp"), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
    result = {"schemaVersion": 1, "schema": "ack-release-linux-increment-replay/1",
              "status": "running", "startedAt": now(), "revision": args.revision, "sourceTree": args.tree,
              "host": {"platform": platform.platform(), "python": sys.version},
              "helperSha256": digest(Path(__file__)), "suites": {}, "commands": {},
              "rawCoreBodiesRetained": False,
              "scope": "Fresh installed Linux SDK replay only; no build, predecessor execution, CI/package authenticity assertion, tag or publication."}
    try:
        source = source_record(repo, args.revision, args.tree)
        compressed(output / "source-inventory.json.gz", source)
        source = {k: v for k, v in source.items() if k != "files"}
        result["sourceCheckout"] = source
        manifest, package = package_inventory(repo, sdk, manifest_path, args.revision, args.tree)
        compressed(output / "installation-inventory.json.gz", package.pop("entries"))
        write(output / "package-manifest.json", manifest)
        (output / "sdk-SOURCE.json").write_bytes((sdk / "SOURCE.json").read_bytes())
        result["package"] = package
        tools = {name: digest(sdk / name) for name in TOOL_PATHS}
        require(all(checksum == manifest["linuxRuntime"]["sha256"][name] for name, checksum in tools.items()),
                "installed tool hash differs from embedded package manifest")
        result["packagedToolSha256"] = tools
        write(output / "replay.json", result)
        argv = [sys.executable, "-B", str(repo / "scripts/test-apelod.py"), "--apelod", str(sdk / "bin/apelod"),
                "--stdout-error-device", "/dev/full", "--output", str(output / "apelod.json")]
        command = run_command(argv, repo, env, output, "apelod", args.suite_timeout)
        result["commands"]["apelod"] = command
        require(command["returncode"] == 0 and not command["timedOut"], "PE32 replay failed; see retained command logs")
        report = load(output / "apelod.json")
        require(report["status"] == "passed" and report["mode"] == "installed"
                and report["model"] == "lp64" and not report["sanitized"]
                and report["count"] == len(report["checks"]) == 74 and report["predecessor_count"] == 0
                and report["source_unchanged"] and report["converter_unchanged"]
                and report["converter_sha256"] == {"apelod": tools["bin/apelod"]}, "PE32 report coverage/identity")
        require(all(digest(repo / name) == checksum for name, checksum in report["source_sha256"].items()),
                "PE32 test/converter source identity")
        result["suites"]["apelod"] = {"checks": 74, "reportSha256": digest(output / "apelod.json"),
            "independentOracle": "Existing Python PE byte/layout oracle in the unchanged regression; no predecessor supplied."}
        for name in SUITES:
            directory = output / name
            argv = [sys.executable, "-B", str(repo / "tests/wide-integers" / (name + ".py")),
                    "--staging", str(sdk), "--output", str(directory)]
            command = run_command(argv, repo, env, output, name, args.suite_timeout)
            result["commands"][name] = command
            require(command["returncode"] == 0 and not command["timedOut"], name + " failed; see retained command logs")
            report_path = directory / "qualification.json"
            report = verify_common(name, report_path, source, sdk, tools)
            if name == "em64-cui":
                independent = verify_cui_oracles(report)
                verifier_hash = result["helperSha256"]
            else:
                path = repo / VERIFIERS[name]
                module = runpy.run_path(str(path))
                independent = (module["verify"](report_path, verify_tools=True) if name == "em64-ciu" else
                               module["verify_report"](report, lambda n: (directory / n).read_bytes(), baseline=False))
                verifier_hash = digest(path)
            write(output / (name + "-independent.json"), independent)
            entry = {"checks": len(report["checks"]), "images": len(report["fixtures"]),
                     "runtimeContracts": len(report["runtimeCases"]), "reportSha256": digest(report_path),
                     "independentVerifierSha256": verifier_hash,
                     "independentReceiptSha256": digest(output / (name + "-independent.json")),
                     "semanticDigests": {k: canonical(report[k]) for k in
                         ("fixtures", "runtimeCases", "oracles", "oracleAnchors") if k in report}}
            if name in references:
                entry["referenceComparison"] = compare_reference(report, references[name])
            result["suites"][name] = entry
            write(output / "replay.json", result)
        if args.with_c_frontend:
            path = Path(__file__).with_name("replay_frontend.py")
            module = runpy.run_path(str(path))
            result["frontendHelperSha256"] = digest(path)
            result["cFrontend"] = module["replay"](repo, sdk, output, env, args.revision, args.tree, run_command)
        ending = source_record(repo, args.revision, args.tree)
        result["sourceAtEnd"] = {k: v for k, v in ending.items() if k != "files"}
        require(result["sourceAtEnd"] == source, "source changed during replay")
        _, after = package_inventory(repo, sdk, manifest_path, args.revision, args.tree)
        after.pop("entries")
        require(after == package and tools == {name: digest(sdk / name) for name in TOOL_PATHS},
                "installed package changed during replay")
        result["status"] = "passed"
    except Exception as error:
        result.update(status="failed", error=str(error))
    finally:
        result["finalCoreOmissions"] = omit_cores(output)
        result["completedAt"] = now()
        write(output / "replay.json", result)
    print(json.dumps({"status": result["status"], "report": str(output / "replay.json"),
                      "completedSuites": list(result["suites"]), "error": result.get("error")}, indent=2))
    return int(result["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
