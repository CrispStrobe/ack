#!/usr/bin/env python3
"""Verify the downloaded final CI artifact against its retained receipts."""
import hashlib
import json
from collections import Counter
from pathlib import Path, PurePosixPath
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
WASM = HERE / "artifact/wasm"
PACKAGE = HERE / "inner-extracted"
REVISION = "92e02dc9ebf543ce99da16be6b301eb18b668cb1"
RUN_ID = 46453096033
ARTIFACT_ID = 15396155856


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text())


def identity(path):
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(data), "sha256": sha(data)}


def inventory_hash(entries):
    return sha(json.dumps(entries, sort_keys=True, separators=(",", ":")).encode())


def inventory(directory):
    entries = []
    for p in sorted(directory.rglob("*")):
        check(not p.is_symlink(), "symlink in " + str(p))
        if p.is_file():
            entries.append({"path": p.relative_to(directory).as_posix(),
                            "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())})
    return {"files": entries, "sha256": inventory_hash(entries)}


def verify_file(directory, entry):
    name = entry["path"]
    path = PurePosixPath(name)
    check(not path.is_absolute() and ".." not in path.parts
          and "\\" not in name and path.as_posix() == name, "invalid artifact path " + name)
    p = directory / name
    check(p.is_file() and not p.is_symlink(), "missing artifact " + str(p))
    data = p.read_bytes()
    check({"path": name, "bytes": len(data), "sha256": sha(data)} == entry,
          "artifact identity mismatch " + str(p))
    return data


def git_bytes(path):
    return subprocess.check_output(["git", "show", REVISION + ":" + path], cwd=ROOT)


def verify_execution(run, expected):
    check(run["status"] == "passed" and run["exitCode"] == run["expectedExitCode"] == 0
          and run["timedOut"] is False and run["stderr"] == "", "invalid execution status")
    normalized = run["stdout"].replace("\r\n", "\n")
    check(normalized == run["normalizedOutput"] == run["expectedOutput"] == expected,
          "recorded output does not support pass status")


def main():
    metadata = read(HERE / "github-metadata.json")
    check(metadata["runId"] == RUN_ID, "incorrect workflow run")
    jobs = metadata["jobs"]
    check(jobs and all(j["run_id"] == RUN_ID and j["status"] == "completed"
                      and j["conclusion"] == "success" for j in jobs), "workflow jobs did not succeed")
    check(all(s["status"] == "completed" and s["conclusion"] == "success"
              for j in jobs for s in j["steps"]), "workflow step did not succeed")
    artifacts = [a for a in metadata["artifacts"] if a["id"] == ARTIFACT_ID]
    check(len(artifacts) == 1, "artifact is absent or duplicated")
    artifact = artifacts[0]
    check(artifact["workflow_run"]["id"] == RUN_ID
          and artifact["workflow_run"]["head_sha"] == REVISION and not artifact["expired"],
          "artifact belongs to the wrong source/run or expired")
    outer = HERE / ("artifact-" + str(ARTIFACT_ID) + ".zip")
    outer_id = identity(outer)
    check(outer_id["bytes"] == artifact["size_in_bytes"]
          and "sha256:" + outer_id["sha256"] == artifact["digest"], "GitHub outer ZIP identity mismatch")
    with zipfile.ZipFile(outer) as z:
        check(z.testzip() is None, "outer ZIP CRC failure")
        outer_count = len(z.infolist())
    inner = WASM / "ack-wasm-cpm.zip"
    with zipfile.ZipFile(inner) as z:
        check(z.testzip() is None and len(z.infolist()) == 35, "inner package ZIP failure")

    actual_package = inventory(PACKAGE)
    check(len(actual_package["files"]) == 35, "unexpected complete package inventory")
    check(inventory(WASM / "package") == actual_package, "uploaded package differs from its inner ZIP")
    manifest = read(PACKAGE / "manifest.json")
    build = read(WASM / "build-receipt.json")
    source = manifest["source"]
    check(source["revision"] == REVISION and source["dirty"] is False
          and source["changedPaths"] == [], "wrong or dirty candidate source")
    check(build["source"] == source and build["manifestSha256"] == sha((PACKAGE / "manifest.json").read_bytes()),
          "build receipt differs from manifest")
    check(build["archive"]["sha256"] == sha(inner.read_bytes())
          and build["archive"]["bytes"] == inner.stat().st_size, "inner ZIP differs from build receipt")
    comparison = read(HERE / "cross-revision-comparison.json")
    check(comparison["passed"] and comparison["candidate"]["source"]["revision"] == REVISION
          and comparison["reference"]["source"]["revision"] == "bf7e6db1a4ebab67bbb30ba2effad095098b6c16"
          and comparison["distribution"]["identicalCount"] == 34
          and comparison["targetPayload"]["identicalCount"] == 68
          and comparison["manifest"]["allDifferencesAttributed"], "cross-revision package comparison failed")

    receipt_path = WASM / "check/qualification.json"
    qualification = read(receipt_path)
    check(qualification["status"] == "passed" and qualification["package"] == actual_package
          and qualification["buildManifest"] == manifest, "main qualification package/status mismatch")
    expected_source = {"repository": source["repository"], "revision": REVISION,
                       "sha256": source["sourceTreeSha256"], "dirty": False, "changedPaths": [],
                       "excludedPaths": manifest["sourceExcludedPaths"]}
    check(qualification["compilerSource"] == expected_source, "main qualification source mismatch")
    check(qualification["nativeAck"]["sha256"] == manifest["native"]["ackSha256"]
          and qualification["runner"]["sha256"] == manifest["native"]["emuSha256"], "native oracle identities differ")
    native_inventory = qualification["nativeToolchain"]
    check(len(native_inventory["files"]) == native_inventory["fileCount"] == manifest["native"]["toolchainFileCount"]
          and inventory_hash(native_inventory["files"]) == native_inventory["sha256"] == manifest["native"]["toolchainSha256"],
          "native toolchain inventory commitment differs")
    cases_data = verify_file(WASM / "check", qualification["hostedCaseInput"])
    cases = json.loads(cases_data)
    fixtures = {f["id"]: f for f in qualification["fixtures"]}
    check(len(fixtures) == len(qualification["fixtures"]) == 15 and len(cases) == 14, "fixture count differs")
    for fixture in cases:
        recorded = fixtures[fixture["id"]]
        check(recorded["language"] == fixture["language"]
              and recorded["entrypoints"] == fixture["entrypoints"]
              and recorded["expectedOutput"] == fixture["expectedOutput"]
              and recorded["files"] == {p: sha(s.encode()) for p, s in fixture["files"].items()},
              "fixture source/expectation mismatch")

    groups = {"native": qualification["nativeCells"]}
    check(set(qualification["engines"]) == {"node", "chromium"}, "unexpected API engine set")
    groups.update({name: engine["cells"] for name, engine in qualification["engines"].items()})
    expected_cells = {(f["id"], o) for f in cases for o in (0, 1)} | {("changed-source", 0)}
    native_bytes, native_cells, retained = {}, {}, []
    group_summary = {}
    byte_comparisons = 0
    for name, cells in groups.items():
        check(len(cells) == len(expected_cells) == 29, "incorrect per-host cell count")
        seen = set()
        for cell in cells:
            key = (cell["id"], cell["optimize"])
            check(key in expected_cells and key not in seen, "unexpected or duplicate cell")
            seen.add(key)
            fixture = fixtures[cell["id"]]
            check(cell["language"] == fixture["language"], "cell language mismatch")
            data = verify_file(WASM / "check", cell["artifact"])
            retained.append(cell["artifact"])
            verify_execution(cell["run"], fixture["expectedOutput"])
            if name == "native":
                check(cell["compile"]["exitCode"] == 0 and cell["compile"]["timedOut"] is False,
                      "native compile did not succeed")
                directory = (WASM / "check" / cell["artifact"]["path"]).parent
                for path, value in fixture["files"].items():
                    check(sha((directory / path).read_bytes()) == value, "retained native fixture source mismatch")
                native_bytes[key], native_cells[key] = data, cell
            else:
                check(cell["nativeByteIdentity"] is True and data == native_bytes[key], "hosted COM differs from native")
                check(cell["stages"] and all(s["exitCode"] == 0 for s in cell["stages"]), "hosted compiler stage failed")
                byte_comparisons += 1
        check(seen == expected_cells, "incomplete per-host coverage")
        group_summary[name] = {"status": "passed", "artifactsVerified": len(cells),
                               "recordedExecutionsVerified": len(cells),
                               "languageCounts": dict(Counter(c["language"] for c in cells))}
        if name != "native":
            engine = qualification["engines"][name]
            check(all(c["status"] == "passed" for c in engine["controls"]), "API control did not pass")
            check(len({c["name"] for c in engine["controls"]}) == len(engine["controls"]) == 62,
                  "API control count/name mismatch")
            group_summary[name].update(engine=engine["engine"], controlsPassed=62)
    check(len({a["path"] for a in retained}) == 87, "duplicate retained COM path")
    retained_identity = {"fileCount": 87, "sha256": inventory_hash(sorted(retained, key=lambda x: x["path"]))}
    check(retained_identity == qualification["retainedArtifacts"], "retained COM inventory commitment differs")
    check(len(qualification["oracleControls"]) == 2
          and all(c["status"] == "rejected-as-required" for c in qualification["oracleControls"]),
          "negative oracle controls did not reject")
    check(read(WASM / "check/negative-controls.json") == qualification["oracleControls"], "negative control receipt differs")
    altered = WASM / "check/negative-artifact-control/hello-O0.com"
    modified = next(c for c in qualification["oracleControls"] if c["name"] == "modified-artifact")
    expected_altered = bytearray(native_bytes[("hello", 0)])
    expected_altered[-1] ^= 1
    check(altered.read_bytes() == expected_altered and sha(altered.read_bytes()) == modified["modifiedSha256"]
          and sha(native_bytes[("hello", 0)]) == modified["referenceSha256"], "negative COM evidence differs")
    actual_com_paths = {p.relative_to(WASM / "check").as_posix() for p in (WASM / "check").rglob("*.com")}
    check(actual_com_paths == {a["path"] for a in retained} | {"negative-artifact-control/hello-O0.com"},
          "unexpected retained COM file inventory")

    embedding = {}
    receipts = {"build": identity(WASM / "build-receipt.json"), "api": identity(receipt_path)}
    ui_inventory = []
    for name in ("chromium", "firefox", "webkit"):
        directory = WASM / "embedding" / name
        report = read(directory / "qualification.json")
        check(report["status"] == "passed" and report["package"] == actual_package
              and report["compilerSource"] == source, "UI source/package/status mismatch")
        check(report["nativeQualification"]["sha256"] == sha(receipt_path.read_bytes())
              and report["cases"]["sha256"] == sha(cases_data), "UI input receipt commitment differs")
        for path, value in report["harness"].items():
            check(sha(git_bytes(path)) == value, "UI harness differs from immutable candidate")
        check(len(report["downloads"]) == 7, "UI download count differs")
        for download in report["downloads"]:
            check(download["status"] == "passed" and download["nativeByteIdentity"] is True,
                  "UI download did not pass")
            data = verify_file(directory, download["artifact"])
            key = download["fixture"], download["optimize"]
            check(key in native_cells and download["language"] == native_cells[key]["language"]
                  and download["nativeArtifact"] == native_cells[key]["artifact"]
                  and data == native_bytes[key], "UI download differs from actual native COM")
            ui_inventory.append({**download["artifact"], "path": name + "/" + download["artifact"]["path"]})
        check({p.name for p in directory.glob("*.com")} == {d["artifact"]["path"] for d in report["downloads"]},
              "UI retained file set differs")
        check(len(report["controls"]) == 4 and all(c["status"] == "passed" for c in report["controls"]),
              "UI controls did not pass")
        check(report["pageErrors"] == [] and report["network"]["forbiddenRequests"] == [], "UI browser/network errors")
        check(all(r["method"] == "GET" and not r["hasBody"] and r["url"].startswith("/demos/ack/")
                  for r in report["network"]["requests"]), "UI network policy record differs")
        embedding[name] = {"status": "passed", "engine": report["engine"],
                           "downloadsVerified": 7, "nativeByteComparisons": 7, "controlsPassed": 4,
                           "workers": report["workers"]["count"], "pageErrors": 0,
                           "forbiddenRequests": 0, "offlineModeTested": report["network"]["offlineModeTested"]}
        receipts["embedding-" + name] = identity(directory / "qualification.json")
    check(len(ui_inventory) == len({e["path"] for e in ui_inventory}) == 21, "duplicate UI artifact path")

    cpm = read(WASM / "cpm-files/qualification.json")
    check(cpm["status"] == "passed" and len(cpm["cells"]) == 18, "CP/M file guard result differs")
    check(cpm["ack"]["sha256"] == manifest["native"]["ackSha256"]
          and cpm["emu"]["sha256"] == manifest["native"]["emuSha256"], "CP/M guard native tools differ")
    libsys = next(e for e in manifest["filesystemInventory"] if e["path"] == "/ack/share/ack/cpm/libsys.a")
    check(cpm["runtimeArchive"]["sha256"] == libsys["nativeSha256"], "CP/M guard runtime differs")
    for path, value in cpm["sourceFiles"].items():
        check(sha(git_bytes(path)) == value, "CP/M guard source differs")
    check(sha(git_bytes(cpm["fixture"]["path"])) == cpm["fixture"]["sha256"], "CP/M guard fixture differs")
    for cell in cpm["cells"]:
        check(cell["status"] == "passed" and cell["compile"]["exitCode"] == cell["run"]["exitCode"] == 0
              and not cell["compile"]["timedOut"] and not cell["run"]["timedOut"]
              and cell["run"]["stderr"] == ""
              and cell["run"]["stdout"].replace("\r\n", "\n") == cell["run"]["expectedOutput"], "CP/M guard cell failed")
        check(sha((WASM / "cpm-files" / ("O" + str(cell["optimize"])) / "program.com").read_bytes())
              == cell["artifactSha256"], "CP/M guard retained COM differs")
    receipts["cpm-files"] = identity(WASM / "cpm-files/qualification.json")

    optimizer = read(WASM / "em-opt-binary/qualification.json")
    check(optimizer["status"] == "passed" and optimizer["sourceCheckout"] == expected_source
          and len(optimizer["cells"]) == 4, "optimizer gate source/status/count mismatch")
    check(all(c["exitCode"] == 0 for c in optimizer["commands"]), "optimizer command failed")
    for cell in optimizer["cells"]:
        check(cell["status"] == "passed" and cell["byteIdentityExceptExportMessage"]
              and cell["decoderEncoderRoundtrip"], "optimizer cell failed")
        for field in ("ordinary", "library"):
            data = verify_file(WASM / "em-opt-binary", cell[field])
            roundtrip = (WASM / "em-opt-binary" / cell[field]["path"]).with_suffix(".roundtrip.k")
            check(roundtrip.read_bytes() == data, "optimizer retained roundtrip differs")
    for control in optimizer["negativeControls"]:
        check(control["status"] == "rejected-as-required", "optimizer negative control accepted")
        verify_file(WASM / "em-opt-binary", control["artifact"])
    verify_file(WASM / "em-opt-binary", optimizer["encodedFixture"])
    receipts["em-opt-binary"] = identity(WASM / "em-opt-binary/qualification.json")

    manifest_diffs = comparison["manifest"]["differences"]
    summary = {
        "schemaVersion": 1, "status": "passed", "source": source,
        "verificationMethod": "Read-only validation of downloaded bytes, inventories and retained execution/browser records; downloaded programs were not rerun.",
        "github": {"repository": "CrispStrobe/ack", "runId": RUN_ID,
                   "runUrl": "https://github.com/CrispStrobe/ack/actions/runs/" + str(RUN_ID),
                   "jobs": [{k: j[k] for k in ("id", "name", "status", "conclusion")} for j in jobs],
                   "artifactId": ARTIFACT_ID, "artifactName": artifact["name"],
                   "artifactCreatedAt": artifact["created_at"], "artifactExpiresAt": artifact["expires_at"]},
        "outerZip": {**outer_id, "entries": outer_count, "githubIdentityMatches": True, "crcStatus": "passed"},
        "innerZip": {**identity(inner), "entries": 35, "buildReceiptIdentityMatches": True, "crcStatus": "passed"},
        "ciPackage": {"directory": str(PACKAGE.relative_to(ROOT)), "completeFileCount": 35,
                      "completeInventorySha256": actual_package["sha256"], "manifestSha256": sha((PACKAGE / "manifest.json").read_bytes()),
                      "uploadedDirectoryMatchesInnerZip": True, "receiptInventoriesVerified": 4},
        "crossRevisionComparison": {"report": identity(HERE / "cross-revision-comparison.json"), "status": "passed",
                              "nonManifestFilesIdentical": 34, "targetPayloadFilesIdentical": 68,
                              "referenceRevision": comparison["reference"]["source"]["revision"],
                              "referenceZip": comparison["reference"]["zipIdentityOnly"],
                              "manifestDifferenceCount": len(manifest_diffs),
                              "manifestDifferenceCategories": dict(Counter(
                                  "sourceIdentity" if d["path"][0] == "source"
                                  else "canonicalArchiveNativeHash" if d["path"][0] == "filesystemInventory"
                                  else "nativeBuildHash" if d["path"][0] == "native"
                                  else "emccBanner" for d in manifest_diffs)),
                              "zipReproducibilityClaimed": False},
        "apiQualification": {"status": "passed", "groups": group_summary,
                             "retainedArtifacts": retained_identity, "recordedExecutionsVerified": 87,
                             "actualHostedNativeByteComparisons": byte_comparisons, "oracleControlsRejected": 2,
                             "additionalNegativeComVerified": 1, "caseInputSha256": sha(cases_data)},
        "embeddingQualification": {"status": "passed", "engines": embedding,
                                   "downloadsVerified": 21, "actualNativeByteComparisons": 21,
                                   "downloadInventorySha256": inventory_hash(sorted(ui_inventory, key=lambda x: x["path"]))},
        "guardQualifications": {"cpmFiles": {"status": "passed", "cells": 18, "retainedProgramsVerified": 2},
                                "optimizerBinaryOutput": {"status": "passed", "cells": 4,
                                                          "binaryOutputsAndRoundtripsVerified": 8,
                                                          "negativeControlsRejected": len(optimizer["negativeControls"])}},
        "receipts": receipts,
    }
    destination = HERE / "verification.json"
    destination.write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": summary["status"], "revision": REVISION,
                      "apiArtifactsVerified": 87, "uiDownloadsVerified": 21,
                      "nonManifestFilesIdentical": 34, "targetPayloadFilesIdentical": 68,
                      "report": str(destination.relative_to(ROOT))}, sort_keys=True))


if __name__ == "__main__":
    main()
