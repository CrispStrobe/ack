#!/usr/bin/env python3
"""Fresh CFI/CFU C frontend replay using source-bound retained inputs.

Historical inputs and their independent verifier retain their original source
identities and constants. This new runner compiles those inputs with the SDK
selected by its caller and records new commands, timestamps and tool hashes.
It does not run the old SDK or a separately rebuilt interpreter.
"""

import argparse
from collections import Counter
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import runpy
import sys
import tarfile


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def replay(repo, sdk, output, environment, revision, tree, run_command):
    directory = output / "c-frontend"
    directory.mkdir()
    source = load(sdk / "SOURCE.json")
    require(source["revision"] == revision and source["sourceTree"] == tree, "frontend SDK source")
    tool_names = ("bin/ack", "lib/ack/em_encode", "lib/ack/em_decode", "lib/ack/em_int",
                  "lib/ack/em_cemcom.ansi", "lib/ack/cpp.ansi", "lib/ack/em_opt", "lib/ack/em_ass")
    tools = {name: sha((sdk / name).read_bytes()) for name in tool_names}
    require(all(checksum == source["linuxRuntime"]["sha256"][name] for name, checksum in tools.items()),
            "frontend actual tool bytes")
    report = {"schemaVersion": 1, "status": "running", "revision": revision, "sourceTree": tree,
              "startedAt": now(), "tools": tools, "sdkSourceSha256": sha((sdk / "SOURCE.json").read_bytes()),
              "scriptSha256": sha(Path(__file__).read_bytes()), "checks": [],
              "scope": "Fresh C compilation and execution with the selected installed SDK. Original numeric/source contracts are independently verified under their original identities. Default C types are unchanged.",
              "rawCoreBodiesRetained": False}
    try:
        audit_dir = repo / "doc/audit/2026-12-14"
        prior = load(audit_dir / "em-float-int-local.json")
        archive_path = audit_dir / prior["archive"]
        require(prior["status"] == "passed" and sha(archive_path.read_bytes()) == prior["archiveSha256"],
                "original frontend archive identity")
        historical_verifier = audit_dir / "verify-em-float-int-local.py"
        independent = runpy.run_path(str(historical_verifier))
        with tarfile.open(archive_path, "r:xz") as archive:
            members = archive.getmembers()
            require(len({m.name for m in members}) == len(members) and all(
                m.isfile() and not PurePosixPath(m.name).is_absolute()
                and ".." not in PurePosixPath(m.name).parts and "\\" not in m.name
                and PurePosixPath(m.name).name != "int.core" for m in members),
                "original retained archive member inventory")
            manifest = json.load(archive.extractfile("manifest.json"))
            require(set(manifest["files"]) | {"manifest.json"} == {m.name for m in members}
                    and manifest["head"] == prior["head"] and manifest["tree"] == prior["tree"]
                    and manifest["rawCoreBodiesRetained"] is False, "original retention scope")
            cached = {}
            def read(name):
                if name not in cached:
                    data = archive.extractfile(name).read()
                    item = manifest["files"][name]
                    require(len(data) == item["bytes"] and sha(data) == item["sha256"],
                            "original retained file " + name)
                    cached[name] = data
                return cached[name]
            ordinary, unmasked = (json.loads(read("frontend/" + name)) for name in
                                   ("frontend.json", "unmasked-frontend.json"))
            original_check = independent["verify_frontend"](
                read, ordinary, unmasked, json.loads(read("build/build-receipt.json")))
            report["originalInputProvenance"] = {
                "revision": manifest["head"], "tree": manifest["tree"],
                "archive": prior["archive"], "archiveSha256": prior["archiveSha256"],
                "originalReports": {name: sha(read("frontend/" + name))
                    for name in ("frontend.json", "unmasked-frontend.json")},
                "independentVerifierSha256": sha(historical_verifier.read_bytes()),
                "independentVerification": original_check,
                "scope": "Verified historical fixture and numeric contracts, not newly executed historical toolchain results."}
            for name in ("frontend.json", "unmasked-frontend.json"):
                (directory / ("historical-" + name)).write_bytes(read("frontend/" + name))
            for original, is_unmasked in ((ordinary, False), (unmasked, True)):
                for row in original["records"]:
                    name, case = row["name"], row["case"]
                    require(Path(name).name == name and name not in (".", "..")
                            and all(c.isalnum() or c in "-_." for c in name), "frontend fixture name")
                    work = directory / name
                    work.mkdir()
                    for filename in (("case.c", "mask.e") if is_unmasked else ("case.c",)):
                        data = read("frontend/" + name + "/" + filename)
                        require(sha(data) == row["inputs"][filename]["sha256"], "frontend source identity")
                        (work / filename).write_bytes(data)
                    model = case["model"]
                    opt = "-O1" if "-O1-" in name else "-O0"
                    arguments = ["-m" + model, opt, "-t", "-+t", "-o", "program.out", "case.c"]
                    if is_unmasked:
                        arguments.append("mask.k")
                    require(model in ("em22", "em24", "em44")
                            and row["compiled"]["command"][1:] == arguments, "frontend compiler arguments")
                    env = dict(environment, TMPDIR=str(work), TMP=str(work))
                    records = []
                    def execute(label, argv, status=0):
                        receipt = run_command(argv, work, env, output, "frontend-" + name + "-" + label, 30)
                        records.append(receipt)
                        require(receipt["status"] == "completed" and not receipt["timedOut"]
                                and receipt["returncode"] == status and receipt["stdout"]["bytes"] == 0
                                and receipt["stderr"]["bytes"] == 0 and not receipt["coreOmissions"],
                                "fresh frontend " + name + " " + label + " failed; see retained command logs")
                    if is_unmasked:
                        execute("encode", [sdk / "lib/ack/em_encode", "mask.e", "mask.k"])
                    execute("compile", [sdk / "bin/ack", *arguments])
                    image_hash = sha((work / "program.out").read_bytes())
                    require(image_hash == row["inputs"]["program.out"]["sha256"],
                            "new frontend image differs from the original verified fixture: " + name)
                    expected_status = 41 if row.get("wrongExpectedByte", False) else 0
                    execute("execute", [sdk / "lib/ack/em_int", "-n1000000",
                                        "-mexecution-messages.txt", "program.out"], expected_status)
                    report["checks"].append({"name": name, "unmasked": is_unmasked,
                        "wrongByteControl": row.get("wrongExpectedByte", False), "case": case,
                        "expectedStatus": expected_status, "pass": True, "commands": records,
                        "sourceSha256": sha((work / "case.c").read_bytes()), "imageSha256": image_hash,
                        "messagesSha256": sha((work / "execution-messages.txt").read_bytes())})
                    (directory / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
        cells = Counter((c["case"]["model"], "O1" if "-O1-" in c["name"] else "O0") for c in report["checks"])
        require(cells == {(model, opt): 21 for model in ("em22", "em24", "em44") for opt in ("O0", "O1")}
                and len(report["checks"]) == 126 and sum(c["unmasked"] for c in report["checks"]) == 24
                and sum(c["wrongByteControl"] for c in report["checks"]) == 6, "fresh frontend coverage")
        require(tools == {name: sha((sdk / name).read_bytes()) for name in tool_names}, "frontend SDK tools changed")
        report["summary"] = {"freshCompilations": 126, "freshExecutions": 126,
                             "ordinaryCChecks": 96, "wrongByteControls": 6, "unmaskedControls": 24,
                             "allOriginalImagesMatch": True}
        report["status"] = "passed"
    except Exception as error:
        report.update(status="failed", error=str(error))
        raise
    finally:
        report["completedAt"] = now()
        (directory / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return {"status": "passed", **report["summary"],
            "reportSha256": sha((directory / "qualification.json").read_bytes()),
            "originalInputProvenance": report["originalInputProvenance"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--sdk", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    helper = runpy.run_path(str(Path(__file__).with_name("replay_linux_sdk.py")))
    repo, sdk, manifest, output = (p.resolve() for p in (args.repo, args.sdk, args.manifest, args.output))
    require(platform.system() == "Linux" and platform.machine() in ("x86_64", "AMD64"), "requires Linux x86_64")
    require(not output.exists() and not output.is_relative_to(repo) and not output.is_relative_to(sdk)
            and not repo.is_relative_to(output) and not sdk.is_relative_to(output), "fresh output must be separate")
    output.mkdir(parents=True)
    (output / "tmp").mkdir()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    sys.dont_write_bytecode = True
    env = dict(os.environ, ACKDIR=str(sdk), AB_SANDBOX="no", TMPDIR=str(output / "tmp"),
               TMP=str(output / "tmp"), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
    report = {"schemaVersion": 1, "status": "running", "startedAt": now(),
              "revision": helper["REVISION"], "sourceTree": helper["TREE"],
              "helperSha256": sha(Path(__file__).read_bytes()),
              "sharedHelperSha256": sha(Path(__file__).with_name("replay_linux_sdk.py").read_bytes())}
    try:
        source = helper["source_record"](repo, helper["REVISION"], helper["TREE"])
        report["sourceCheckout"] = {k: v for k, v in source.items() if k != "files"}
        _, package = helper["package_inventory"](repo, sdk, manifest, helper["REVISION"], helper["TREE"])
        package.pop("entries")
        report["package"] = package
        report["frontend"] = replay(repo, sdk, output, env, helper["REVISION"], helper["TREE"], helper["run_command"])
        after = helper["source_record"](repo, helper["REVISION"], helper["TREE"])
        require(after == source, "source changed during fresh frontend replay")
        _, current = helper["package_inventory"](repo, sdk, manifest, helper["REVISION"], helper["TREE"])
        current.pop("entries")
        require(current == package, "SDK changed during fresh frontend replay")
        report["status"] = "passed"
    except Exception as error:
        report.update(status="failed", error=str(error))
    finally:
        report["finalCoreOmissions"] = helper["omit_cores"](output)
        report["completedAt"] = now()
        (output / "frontend-replay.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "report": str(output / "frontend-replay.json"),
                      "error": report.get("error")}, indent=2))
    return int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
