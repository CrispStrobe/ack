#!/usr/bin/env python3
"""Recheck retained CIF/CUF results; actual core bodies require the original ZIP."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import tarfile


HERE = Path(__file__).resolve().parent
PREFIX = "em64-integer-float-public"
NATIVE = runpy.run_path(str(HERE / "verify-em64-integer-float-native.py"))
digest, require = NATIVE["digest"], NATIVE["require"]
EMPTY = sha256(b"").hexdigest()


def sha(raw):
    return sha256(raw).hexdigest()


def read(name):
    raw = (HERE / name).read_bytes()
    return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)


def verify():
    receipt = read(PREFIX + ".json")
    api = read(PREFIX + "-final-workflow.json.gz")
    omissions = read(PREFIX + "-omissions.json.gz")
    integration = read("em64-integer-float-integration.json")
    native = read("em64-integer-float-native.json")
    first = read("em64-integer-float-public-gates.json")
    run, job = api["workflow"], api["jobs"][0]
    artifact, = api["artifacts"]
    require(len(api["jobs"]) == 1 and
            run["id"] == job["run_id"] == artifact["workflow_run"]["id"] == receipt["runId"] == 49177363062
            and job["id"] == receipt["jobId"] == 151281869419, "workflow identity")
    require(run["status"] == job["status"] == "completed" and
            run["conclusion"] == job["conclusion"] == receipt["widerJobConclusion"] == "success",
            "final workflow outcome")
    require(run["head_sha"] == artifact["workflow_run"]["head_sha"] == receipt["head"] ==
            integration["commits"]["reviewed"]["sha"] and
            receipt["checkout"] == integration["commits"]["tested"]["sha"] and
            receipt["tree"] == integration["commits"]["reviewed"]["tree"] ==
            integration["commits"]["tested"]["tree"] == integration["commits"]["merged"]["tree"],
            "reviewed source")
    require(artifact["id"] == receipt["artifactId"] == 16706538467 and
            artifact["name"] == receipt["artifactName"] == "ack-wasm-targets-" + receipt["checkout"] and
            artifact["digest"] == "sha256:" + receipt["archiveSha256"] and
            artifact["size_in_bytes"] == receipt["archiveBytes"] == 251057759,
            "original archive identity")
    require(len(receipt["verifiedSteps"]) == len(first["requiredSteps"]) == 13 and
            receipt["verifiedSteps"] == [s["name"] for s in first["requiredSteps"]], "step identities")
    for step in first["requiredSteps"]:
        matches = [s for s in job["steps"] if s["name"] == step["name"]]
        require(len(matches) == 1 and matches[0]["number"] == step["number"] and
                matches[0]["conclusion"] == "success", "original step outcome")
    require(sha((HERE / "em64-integer-float-native.json").read_bytes()) == receipt["nativeReceiptSha256"]
            and native["sourceInventorySha256"] == receipt["sourceInventorySha256"] ==
            integration["sourceInventorySha256"], "native binding")
    for name, checksum in receipt["verifierSha256"].items():
        folder = HERE.parent / "2026-12-13" if name == "verify-em64-ciu-corrected-public.py" else HERE
        require(sha((folder / name).read_bytes()) == checksum, "original verifier")
    packed = (HERE / receipt["ledger"]).read_bytes()
    require(receipt["ledger"] == PREFIX + "-ledger.json.gz" and sha(packed) == receipt["ledgerSha256"],
            "ledger identity")
    raw = gzip.decompress(packed)
    require(not re.search(rb'"(?:file_uri|filesHex|artifactBase64|coreHex)"|[?&](?:sig|signature|token|access_token|x-amz-signature)=',
                          raw, re.I), "unexpected payload or transient URL")
    ledger = json.loads(raw)
    require(set(ledger) == {"entries", "engines", "runtimeCases", "nativeTools", "omittedStandaloneCores"},
            "retained field inventory")
    require(receipt["corePayloadsRetained"] is False and omissions["corePayloadsRetained"] is False and
            omissions["artifactId"] == receipt["artifactId"] and
            omissions["archiveSha256"] == receipt["archiveSha256"], "omission provenance")
    require(len(ledger["omittedStandaloneCores"]) == receipt["standaloneCoreFilesOmitted"] ==
            len(omissions["standaloneCores"]) == 269, "standalone omission count")
    for name, info in omissions["standaloneCores"].items():
        require(set(info) == {"bytes", "sha256"} and info["bytes"] > 0 and
                info["sha256"] == ledger["omittedStandaloneCores"][name] and
                re.fullmatch("[0-9a-f]{64}", info["sha256"]), "standalone core metadata")
    require(len(ledger["entries"]) == 2988 and all(
        isinstance(info, list) and len(info) == 2 and info[0] >= 0 and
        re.fullmatch("[0-9a-f]{64}", info[1]) for info in ledger["entries"].values()), "member hashes")

    archive_path = HERE / "em64-integer-float-native.tar.xz"
    require(sha(archive_path.read_bytes()) == integration["sha256"][archive_path.name], "native archive")
    with tarfile.open(archive_path, "r:xz") as archive:
        for bits in ("32", "64"):
            report_raw = archive.extractfile("em64-integer-float-native/" + bits + "/qualification.json").read()
            require(sha(report_raw) == native["profiles"][bits]["reportSha256"], "native report")
            report = json.loads(report_raw)
            require(report["runtimeCases"] == ledger["runtimeCases"] and
                    all(digest(report[key]) == value for key, value in receipt["referenceDigests"].items()),
                    "native fixture, expectation and oracle agreement")
    expected = {c["name"]: c for c in ledger["runtimeCases"]}
    require(len(expected) == len(ledger["runtimeCases"]) == 936 and
            set(ledger["engines"]) == set(receipt["engines"]) == {"node", "chromium", "firefox", "webkit"},
            "runtime coverage")
    engines = {}
    for engine, rows in ledger["engines"].items():
        require(rows.keys() == expected.keys(), "engine cases")
        counts, masks = Counter(), Counter()
        core_entries = []
        for label, row in rows.items():
            ref = expected[label]
            require(row["imageSha256"] == ref["imageSha256"], "input image")
            if ref["model"] == "em24":
                require(row == {"imageSha256": ref["imageSha256"], "refusal": "UNSUPPORTED_OPTION"},
                        "EM24 refusal")
                counts["refusedEm24Cases"] += 1
                continue
            counts["executedCases"] += 1
            keys = {"imageSha256", "exitCode", "stdoutSha256", "stderrSha256", "messagesSha256"}
            require(row["exitCode"] == ref["expectStatus"] and
                    row["stdoutSha256"] == sha(bytes.fromhex(ref["expectStdoutHex"])) and
                    (row["stderrSha256"] == EMPTY) == ref["expectStderrEmpty"] and
                    all(re.fullmatch("[0-9a-f]{64}", row[k]) for k in keys if k.endswith("Sha256")),
                    "execution status or output hash")
            if "expectFraWarning" in ref:
                keys.add("fraWarning")
                require(row["fraWarning"] == ref["expectFraWarning"], "function-result warning")
                counts["fraWarningsChecked"] += 1
            if not ref["expectStderrEmpty"]:
                keys.update(("trap", "coreBytes", "coreSha256", "ignoreMask"))
                require(row["trap"] == ref["expectStderrIncludes"] and
                        row["ignoreMask"] == ref["expectIgnoreMask"] and row["coreBytes"] > 0 and
                        re.fullmatch("[0-9a-f]{64}", row["coreSha256"]), "trap or core metadata")
                masks[str(row["ignoreMask"])] += 1
                core_entries.append({"case": label, "bytes": row["coreBytes"], "sha256": row["coreSha256"]})
                if "expectStackBytes" in ref:
                    keys.add("stackBytes")
                    require(row["stackBytes"] == ref["expectStackBytes"], "stack depth")
                    counts["stackDepthsChecked"] += 1
                if "expectFraDefined" in ref:
                    keys.update(("fraDefined", "fraSize"))
                    require(row["fraDefined"] == ref["expectFraDefined"] and
                            row["fraSize"] == ref["expectFraSize"], "function-result registers")
                    counts["fraRegistersChecked"] += 1
            require(set(row) == keys, "unexpected retained field")
        totals = receipt["engines"][engine]
        require(all(counts[k] == totals[k] for k in counts) and
                dict(counts) == dict(executedCases=624, refusedEm24Cases=312, fraWarningsChecked=10,
                                    stackDepthsChecked=372, fraRegistersChecked=12) and
                dict(masks) == totals["ignoreMaskCounts"] == {"0": 402, "1024": 24} and
                totals["verifiedCoreDumps"] == len(core_entries) == 426 and totals["controls"] == 5,
                "engine totals")
        require(digest(core_entries) == omissions["embeddedCoreResults"][engine]["sha256"] and
                omissions["embeddedCoreResults"][engine]["count"] == len(core_entries),
                "embedded core omission inventory")
        engines[engine] = {**counts, "coreExpectations": len(core_entries)}
    require(receipt["distinctCoreResultsChecked"] == omissions["distinctCoreResultsOmitted"] == 1704 and
            omissions["embeddedCoreOccurrencesOmitted"] == 3408, "total core omission count")
    return dict(status="passed", engines=engines, coreBodiesRechecked=False,
                originalArchiveRechecked=False, scope="Retained contracts, result metadata and original provenance.")


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
