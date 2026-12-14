#!/usr/bin/env python3
"""Audit the public CFI/CFU evidence for ACK #371 from the original Actions ZIP.

Run from the repository root. The input folder holds metadata.json and public.zip.
Metadata contains head, tree, checkout, runId and the original GitHub run, job
and artifact objects. --native-receipt also compares the two native profiles.
Only aggregate results and a whitelist of numeric and hashed fields are retained.
--verify-retained rechecks that ledger without claiming to recheck omitted cores.
--remove-original-after-retention removes the ZIP only after its ledger verifies.
"""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import runpy
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
NATIVE = HERE / "verify-em-float-int-native.py"
CORE = Path("doc/audit/2026-12-13/verify-em64-ciu-corrected-public.py")
native, previous = runpy.run_path(str(NATIVE)), runpy.run_path(str(CORE))
sha, digest, require, git = (native[k] for k in ("sha", "digest", "require", "git"))
HEAD = "5438a910a1ca77b0804aff93deb82351a95cc7e6"
TREE = "0b593fd567e4838c912b55fb74fe3bb1d698533d"
SUITE = "em-float-int"
OUTPUT = "em-float-int"
CONTROLS = {"oracle-rejects-wrong-status-and-bytes",
            "oracle-rejects-missing-corrupt-or-extra-core-and-wrong-trap",
            "oracle-rejects-wrong-ignore-mask", "fresh-state-after-interpreter-refusal",
            "fresh-files-and-repeat-on-one-runner"}
# Independent clean Linux component replay with HEAD's complete Git tree.
# Exclude predecessor fixtures, host paths, tool hashes and diagnostics.
REFERENCE = {
    "fixtures": "5c8a62251f6d9b19f9b7413d745d00ffe427b6fc8cd0cc057a4dea4985b1ed47",
    "runtimeCases": "3302cb72219566e172321f4b48c076e6afbc5e4e9e6a62011dcdd5a059816d44",
    "oracles": "c0ff1af262e59772699b4f0756e92c6abda2e228b7d391a4b0c83b2ac153a0e6",
    "oracleAnchors": "d8a9d6a5d0fd7e7606c056bd3f9293022eb7b94f85a0be064f8294430397e53b"
}


def verify_pull_request_binding(meta):
    """Keep the original run intact when GitHub omits its merged PR association."""
    workflow_run, checkout = meta["run"], meta["checkout"]
    associations = workflow_run["pull_requests"]
    if any(p["number"] == 371 and p["head"]["sha"] == HEAD for p in associations):
        return dict(kind="workflow-run-pull-requests")
    # Do not replace a conflicting association or synthesize missing API fields.
    # A complete, independently fetched PR object and both Git parent sets bind
    # the exact reviewed source to this run's already-checked head and checkout.
    require(associations == [], "conflicting workflow PR association")
    pr = meta.get("pullRequest")
    require(isinstance(pr, dict) and pr["number"] == 371 and
            pr["url"] == "https://api.github.com/repos/CrispStrobe/ack/pulls/371" and
            pr["head"]["sha"] == HEAD and pr["head"]["ref"] == workflow_run["head_branch"] and
            all(pr[side]["repo"]["id"] == 1476300213 and
                pr[side]["repo"]["full_name"] == "CrispStrobe/ack" for side in ("head", "base")) and
            pr["base"]["ref"] == "main" and pr["state"] == "closed" and pr["merged"] is True,
            "separate PR source binding")
    expected_parents = [pr["base"]["sha"], HEAD]
    merge = pr["merge_commit_sha"]
    require(re.fullmatch(r"[0-9a-f]{40}", merge) and native["tree"](merge) == TREE,
            "merged PR tree")
    for revision in (checkout, merge):
        parents = [line[7:] for line in git("cat-file", "commit", revision).decode().splitlines()
                   if line.startswith("parent ")]
        require(parents == expected_parents, "PR checkout or merge parents")
    return dict(kind="separate-merged-pull-request", url=pr["url"],
                pullRequestMetadataSha256=digest(pr), merge=merge, base=pr["base"]["sha"])


def verify_origin_metadata(meta):
    job, artifact, run = meta["job"], meta["artifact"], meta["runId"]
    checkout, workflow_run = meta["checkout"], meta["run"]
    require(meta["head"] == HEAD and meta["tree"] == TREE and
            re.fullmatch(r"[0-9a-f]{40}", checkout) and workflow_run["id"] == run and
            workflow_run["head_sha"] == HEAD and workflow_run["event"] == "pull_request" and
            workflow_run["path"] == ".github/workflows/wasm.yml" and
            workflow_run["name"] == "Wasm hosted compiler", "reviewed source or workflow identity")
    source = artifact["workflow_run"]
    require(job["name"] == "multi-language-cpm" and source["id"] == job["run_id"] == run and
            source["repository_id"] == source["head_repository_id"] == 1476300213 and
            source["head_sha"] == HEAD and artifact["name"] == "ack-wasm-targets-" + checkout,
            "Wasm workflow or artifact identity")
    require(workflow_run["repository"]["id"] == workflow_run["head_repository"]["id"] == 1476300213
            and workflow_run["head_commit"]["id"] == HEAD
            and workflow_run["head_commit"]["tree_id"] == TREE, "repository or source binding")
    pr_binding = verify_pull_request_binding(meta)
    require(native["tree"](HEAD) == native["tree"](checkout) == TREE and
            "parent " + HEAD in git("cat-file", "commit", checkout).decode().splitlines(),
            "reviewed and tested Git revisions")
    require(git("show", HEAD + ":" + CORE.as_posix()) == CORE.read_bytes(), "historical core verifier")
    workflow = git("show", HEAD + ":.github/workflows/wasm.yml").decode()
    gates = [part.splitlines()[0] for part in workflow.split("      - name: ")[1:]
             if "scripts/test-wasm-em64.py" in part]
    require(len(set(gates)) == 15 and all(sum(s["name"] == name and s["conclusion"] == "success"
            for s in job["steps"]) == 1 for name in gates), "required exact64 steps")
    return dict(runId=run, jobId=job["id"], widerJobConclusion=job.get("conclusion"),
                widerWorkflowConclusion=workflow_run.get("conclusion"),
                workflowAttempt=workflow_run.get("run_attempt"),
                verifiedSteps=gates, artifactId=artifact["id"], artifactName=artifact["name"],
                pullRequestBinding=pr_binding)


def verify_origin(meta, archive):
    origin = verify_origin_metadata(meta)
    with archive.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    require(archive.stat().st_size == meta["artifact"]["size_in_bytes"] and
            "sha256:" + checksum == meta["artifact"]["digest"], "original ZIP size or digest")
    return dict(**origin, archiveBytes=archive.stat().st_size, archiveSha256=checksum)


def verify_package(read, src, source_count):
    manifest = read("package/manifest.json")
    m, build = json.loads(manifest), json.loads(read("build-receipt.json"))
    source = {k: src[k] for k in ("repository", "revision", "dirty", "changedPaths")}
    source.update(sourceTreeSha256=src["sha256"], sourceFileCount=source_count)
    require(build["source"] == m["source"] == source and build["manifestSha256"] == sha(manifest)
            and m["sourceExcludedPaths"] == src["excludedPaths"]
            and m["toolchain"]["emscriptenVersion"] == "4.0.23"
            and m["toolchain"]["compilerSourceRevision"] == "7a5d93b50f6a3a35e85a0d2fc9e667b8498e6aed",
            "package source, build receipt or Emscripten version")
    packed = read("ack-wasm.zip")
    require(len(packed) == build["archive"]["bytes"] and sha(packed) == build["archive"]["sha256"]
            and read("ack-wasm-cpm.zip") == packed, "distributed package identity")
    files = {f["path"]: f for f in m["files"]}
    with ZipFile(io.BytesIO(packed)) as package:
        require(len(files) == len(m["files"]) == len(package.namelist()) - 1
                and set(package.namelist()) == set(files) | {"manifest.json"}
                and package.read("manifest.json") == manifest, "package inventory")
        for path, entry in files.items():
            data = package.read(path)
            require(len(data) == entry["bytes"] and sha(data) == entry["sha256"]
                    and data == read("package/" + path), path)
    stage = m["stages"]["/ack/lib/ack/em_int"]
    assets = ["em.mjs", "em-worker.mjs", "em-runtime.mjs", "cpm-runtime.mjs"]
    for name in assets:
        require(sha(git("show", HEAD + ":wasm/" + name)) == files[name]["sha256"], name)
    assets.extend((stage["module"], stage["wasm"]))
    runner = {k + "Sha256": files[stage[k]]["sha256"] for k in ("module", "wasm")}
    return (dict(manifestSha256=sha(manifest), source=source, runner=runner),
            {n: files[n]["sha256"] for n in assets}, len(files), sha(packed))


def verify_engine(name, result, package, cases, images):
    engine = result["engine"]
    require(result["status"] == "passed" and result["package"] == package and
            engine["name"] == name and engine["version"], "engine identity")
    if name == "node":
        require(engine["version"] == "22.16.0", "Node version")
    else:
        obs = result["observations"]
        require(engine["playwrightVersion"] == "1.62.0" and result["mainThreadTimerTicks"] > 0
                and not obs["externalRequests"] and not obs["pageErrors"] and
                len(obs["workers"]) >= 777 and len(set(obs["workers"])) == 1 and
                re.fullmatch(r"http://127\.0\.0\.1:[0-9]+/package/em-worker\.mjs", obs["workers"][0]),
                "browser isolation or worker evidence")
    controls = result["controls"]
    require(len(controls) == 5 and {c["name"] for c in controls if c["status"] == "passed"} == CONTROLS,
            "missing or failed controls")
    rows = {r["name"]: r for r in result["cases"]}
    require(len(rows) == len(result["cases"]) and rows.keys() == cases.keys(), "engine case set")
    safe, masks, counts = {}, Counter(), Counter()
    for label, contract in cases.items():
        row = rows[label]
        require(row["model"] == contract["model"] and row["artifactSha256"] == contract["imageSha256"],
                label)
        safe[label] = item = {"imageSha256": contract["imageSha256"]}
        if contract["model"] == "em24":
            require(row["status"] == "refused-as-required" and row["executed"] is False and
                    row["code"] == "UNSUPPORTED_OPTION" and not row.get("filesHex"), label)
            item["refusal"] = row["code"]
            counts["refusedEm24Cases"] += 1
            continue
        counts["executedCases"] += 1
        require(row["executed"] is True and row["status"] == "passed" and
                row["runner"] == package["runner"] and row["manifestSha256"] == package["manifestSha256"]
                and row["exitCode"] == contract["expectStatus"]
                and row["stdoutHex"] == contract["expectStdoutHex"], label)
        messages, diagnostic = bytes.fromhex(row["messagesHex"]), bytes.fromhex(row["stderrHex"])
        item.update(exitCode=row["exitCode"], stdoutSha256=sha(bytes.fromhex(row["stdoutHex"])),
                    stderrSha256=sha(diagnostic), messagesSha256=sha(messages))
        for key, text, retained_key, count in (
                ("expectFraWarning", b"Returned function result may be garbled",
                 "fraWarning", "fraWarningsChecked"),
                ("expectFloatWarning", b"Local float expected",
                 "floatWarning", "floatWarningsChecked")):
            if key in contract:
                warned = text in messages
                require(type(contract[key]) is bool and warned is contract[key], label)
                item[retained_key] = warned
                counts[count] += 1
        if not previous["expected_core"](contract):
            require(not diagnostic and row["filesHex"] == {}, label)
            continue
        trap = contract["expectStderrIncludes"]
        require(f'(Fatal error) program.out: trap "{trap}" not caught'.encode() in diagnostic and
                set(row["filesHex"]) == {"int.core"}, label)
        core = bytes.fromhex(row["filesHex"]["int.core"])
        header = previous["core_check"](core, images[label], contract["model"], contract["expectIgnoreMask"])
        masks[header["IgnMask"]] += 1
        item.update(trap=trap, coreBytes=len(core), coreSha256=sha(core), ignoreMask=header["IgnMask"])
        if "expectStackBytes" in contract:
            item["stackBytes"] = header["LB"] - header["SP"]
            require(item["stackBytes"] == contract["expectStackBytes"], label)
            counts["stackDepthsChecked"] += 1
        if "expectFraDefined" in contract:
            require(header["FRA_def"] == int(contract["expectFraDefined"]) and
                    header["FRASize"] == contract["expectFraSize"], label)
            item.update(fraDefined=bool(header["FRA_def"]), fraSize=header["FRASize"])
            counts["fraRegistersChecked"] += 1
    require(counts == dict(executedCases=777, refusedEm24Cases=414, fraWarningsChecked=30,
                            floatWarningsChecked=48, stackDepthsChecked=342, fraRegistersChecked=18) and
            masks == {0: 318, 1024: 30} and
            result["summary"] == dict(executedCases=777, refusedEm24Cases=414, controls=5),
            "engine totals")
    return dict(**counts, controls=5, verifiedCoreDumps=sum(masks.values()), ignoreMaskCounts=masks,
                version=engine["version"]), safe


def audit(folder, reference=None):
    meta = json.loads((folder / "metadata.json").read_bytes())
    archive = folder / "public.zip"
    origin = verify_origin(meta, archive)
    checkout = meta["checkout"]
    source_hash, count = native["inventory"](HEAD)
    source = dict(repository="https://github.com/CrispStrobe/ack", revision=checkout,
                  dirty=False, changedPaths=[], sha256=source_hash,
                  excludedPaths=[".obj", ".ninja_log", "compile_commands.json", "bdos.img"])
    if reference:
        ref = json.loads(reference.read_bytes())
        require(ref["status"] == "passed" and ref["head"] == HEAD and ref["tree"] == TREE
                and native["tree"](ref["checkout"]) == TREE and ref["sourceInventorySha256"] == source_hash
                and set(ref["profiles"]) == {"32", "64"}
                and ref["candidateFixturesSha256"] == REFERENCE["fixtures"]
                and ref["runtimeContractsSha256"] == REFERENCE["runtimeCases"]
                and ref["oraclesSha256"] == REFERENCE["oracles"]
                and ref["oracleAnchorsSha256"] == REFERENCE["oracleAnchors"], "native comparison")
    hosts, evidence, ledger = {}, {}, {}
    with ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and all(not PurePosixPath(n).is_absolute()
                and ".." not in PurePosixPath(n).parts and "\\" not in n for n in names), "ZIP paths")

        def read(name):
            data = z.read("wasm/" + name)
            ledger[name] = [len(data), sha(data)]
            return data

        directory = SUITE + "-native/"
        report = json.loads(read(directory + "qualification.json"))
        require(report["status"] == "passed" and report["sourceCheckout"] == report["sourceAtEnd"] == source,
                "native source")
        require(all(digest(report[k]) == value for k, value in REFERENCE.items()), "clean replay mismatch")
        summary = native["verify_report"](report, lambda n: read(directory + n), baseline=False)
        if reference:
            require(all(ref["profiles"][bits]["candidateEncodedInputsSha256"]
                        == summary["candidateEncodedInputsSha256"] for bits in ("32", "64")),
                    "native/public pre-optimization compact inputs differ")
        package, assets, entries, packed_sha = verify_package(read, source, count)
        cases = {c["name"]: c for c in report["runtimeCases"]}
        images = {name: read(directory + case["image"]) for name, case in cases.items()}
        # Include every optional warning, invalid-stack and result-area expectation verbatim.
        expected = []
        for label, case in cases.items():
            item = {k: v for k, v in case.items() if k not in ("image", "imageSha256")}
            item.update(expectCoreDump=previous["expected_core"](case), artifactSha256=case["imageSha256"],
                        artifactBase64=base64.b64encode(images[label]).decode("ascii"))
            expected.append(item)
        payload_hash = digest(dict(package=package, cases=expected))
        paths = {directory + "qualification.json": ledger[directory + "qualification.json"][1],
                 "extracted/manifest.json": package["manifestSha256"]}
        paths.update({"extracted/" + n: h for n, h in assets.items()})
        paths.update({directory + c["image"]: c["imageSha256"] for c in cases.values()})
        harness = {p: sha(git("show", HEAD + ":" + p))
                   for p in ("tests/wasm/em64-values.mjs", "scripts/test-wasm-em64.py")}
        for browser in ("chromium", "firefox", "webkit"):
            prefix = SUITE + "-hosts/" + browser + "/"
            host = json.loads(read(prefix + "qualification.json"))
            require(host["status"] == "passed" and host["package"] == package
                    and digest(json.loads(read(prefix + "runner-cases.json"))) == payload_hash, browser)
            suffix = ".obj/wasm/" + directory + "qualification.json"
            root, = (p[:-len(suffix)] for p in host["inputs"] if p.endswith("/" + suffix))
            inputs = {root + ".obj/wasm/" + p: h for p, h in paths.items()}
            inputs.update({root + p: h for p, h in harness.items()})
            require(host["inputs"] == inputs, "runner input hashes")
            require(set(host["engines"]) == ({browser, "node"} if browser == "chromium" else {browser}),
                    "engine set")
            for engine, result in host["engines"].items():
                require(json.loads(read(prefix + engine + "-raw.json")) == result and
                        host["summary"][engine] == result["summary"], "duplicate result mismatch")
                hosts[engine], evidence[engine] = verify_engine(engine, result, package, cases, images)
        # Other suites can include standalone native dumps. Keep only their hashes.
        omitted = {name: dict(bytes=z.getinfo(name).file_size, sha256=sha(z.read(name)))
                   for name in names if PurePosixPath(name).name == "int.core"}
        require(not any(n.startswith("wasm/" + directory) for n in omitted), "unexpected native dump")
    safe = dict(schemaVersion=1, head=HEAD, checkout=checkout, tree=TREE,
                entries=ledger, omittedStandaloneCores=omitted, engines=evidence,
                runtimeCases=report["runtimeCases"], nativeTools=report["tools"],
                originalMetadata=meta,
                omissions=dict(coreBodies="All CFI/CFU engine core bodies and standalone native dumps omitted",
                               diagnosticBytes="Only hashes and checked warning/trap flags retained",
                               distinctEngineCoreResults=4 * 348,
                               duplicatedCoreOccurrencesOmitted=2 * 4 * 348))
    retained = folder / (OUTPUT + "-public-ledger.json.gz")
    retained.write_bytes(gzip.compress(json.dumps(safe, sort_keys=True, separators=(",", ":")).encode(), mtime=0))
    return dict(schemaVersion=1, status="passed", repository="CrispStrobe/ack", pullRequest=371,
                head=HEAD, checkout=checkout, tree=TREE, **origin, sourceInventorySha256=source_hash,
                sourceFiles=count, package=package, packageEntries=entries, packageZipSha256=packed_sha,
                harness=harness, inputsPerBrowser=len(inputs), native=summary, engines=hosts,
                referenceDigests=REFERENCE, nativeReceiptSha256=sha(reference.read_bytes()) if reference else None,
                verifierSha256={p.name: sha(p.read_bytes()) for p in (Path(__file__), CORE, NATIVE)},
                ledger=retained.name, ledgerSha256=sha(retained.read_bytes()), corePayloadsRetained=False,
                standaloneCoreFilesOmitted=len(omitted), distinctCoreResultsChecked=4*348,
                scope="CFI/CFU public EM22 and EM44 execution, EM24 API refusal and 15 exact64 step outcomes. "
                      "The wider Wasm job has a separate conclusion.")


def verify_retained(folder):
    """Recheck the safe ledger, not the intentionally omitted original cores."""
    receipt_path = folder / (OUTPUT + "-public.json")
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["status"] == "passed" and receipt["head"] == HEAD and receipt["tree"] == TREE
            and receipt["referenceDigests"] == REFERENCE and receipt["corePayloadsRetained"] is False,
            "retained receipt identity")
    retained = folder / receipt["ledger"]
    require(retained.parent == folder and retained.name == OUTPUT + "-public-ledger.json.gz"
            and sha(retained.read_bytes()) == receipt["ledgerSha256"], "retained ledger digest")
    safe = json.loads(gzip.decompress(retained.read_bytes()))
    require(set(safe) == {"schemaVersion", "head", "checkout", "tree", "entries",
                          "omittedStandaloneCores", "engines", "runtimeCases", "nativeTools",
                          "originalMetadata", "omissions"} and safe["schemaVersion"] == 1,
            "unexpected retained ledger fields")
    require(safe["omissions"] == dict(
                coreBodies="All CFI/CFU engine core bodies and standalone native dumps omitted",
                diagnosticBytes="Only hashes and checked warning/trap flags retained",
                distinctEngineCoreResults=1392, duplicatedCoreOccurrencesOmitted=2784),
            "retained omission schema or counts")
    require(safe["head"] == HEAD and safe["tree"] == TREE and safe["checkout"] == receipt["checkout"],
            "retained source identities")
    require(digest(safe["runtimeCases"]) == REFERENCE["runtimeCases"], "retained runtime contracts")
    cases = {c["name"]: c for c in safe["runtimeCases"]}
    require(len(cases) == len(safe["runtimeCases"]) == 1191 and
            Counter(c["model"] for c in cases.values()) == dict(em22=414, em24=414, em44=363),
            "retained case inventory")
    for name, (size, checksum) in safe["entries"].items():
        require(not PurePosixPath(name).is_absolute() and ".." not in PurePosixPath(name).parts
                and "\\" not in name and type(size) is int and size >= 0
                and re.fullmatch(r"[0-9a-f]{64}", checksum), "retained input hash")
    origin = verify_origin_metadata(safe["originalMetadata"])
    require(all(receipt[key] == value for key, value in origin.items()), "retained original workflow metadata")
    artifact = safe["originalMetadata"]["artifact"]
    require(artifact["id"] == receipt["artifactId"] and
            artifact["workflow_run"]["head_sha"] == HEAD and
            artifact["workflow_run"]["id"] == receipt["runId"] and
            artifact["size_in_bytes"] == receipt["archiveBytes"] and
            artifact["digest"] == "sha256:" + receipt["archiveSha256"], "retained original ZIP identity")
    require(set(safe["engines"]) == {"node", "chromium", "firefox", "webkit"}, "retained engines")
    totals = {}
    empty = sha(b"")
    for engine, rows in safe["engines"].items():
        require(rows.keys() == cases.keys(), "retained engine case set")
        counts, masks = Counter(), Counter()
        for name, case in cases.items():
            row = rows[name]
            keys = {"imageSha256"}
            require(row["imageSha256"] == case["imageSha256"], name)
            if case["model"] == "em24":
                keys.add("refusal")
                require(row["refusal"] == "UNSUPPORTED_OPTION", name)
                counts["refusedEm24Cases"] += 1
            else:
                counts["executedCases"] += 1
                keys.update(("exitCode", "stdoutSha256", "stderrSha256", "messagesSha256"))
                require(row["exitCode"] == case["expectStatus"] and row["stdoutSha256"] == empty,
                        name)
                for key in ("stdoutSha256", "stderrSha256", "messagesSha256"):
                    require(re.fullmatch(r"[0-9a-f]{64}", row[key]), name)
                for contract, field, count in (("expectFraWarning", "fraWarning", "fraWarningsChecked"),
                                                ("expectFloatWarning", "floatWarning", "floatWarningsChecked")):
                    if contract in case:
                        keys.add(field)
                        require(type(row[field]) is bool and row[field] == case[contract], name)
                        counts[count] += 1
                if previous["expected_core"](case):
                    keys.update(("trap", "coreBytes", "coreSha256", "ignoreMask"))
                    require(row["trap"] == case["expectStderrIncludes"] and
                            type(row["coreBytes"]) is int and 0 < row["coreBytes"] <= 16 * 1024 * 1024
                            and re.fullmatch(r"[0-9a-f]{64}", row["coreSha256"]) and
                            type(row["ignoreMask"]) is int and row["ignoreMask"] == case["expectIgnoreMask"], name)
                    masks[row["ignoreMask"]] += 1
                    if "expectStackBytes" in case:
                        keys.add("stackBytes")
                        require(row["stackBytes"] == case["expectStackBytes"], name)
                        counts["stackDepthsChecked"] += 1
                    if "expectFraDefined" in case:
                        keys.update(("fraDefined", "fraSize"))
                        require(type(row["fraDefined"]) is bool and row["fraDefined"] == case["expectFraDefined"]
                                and row["fraSize"] == case["expectFraSize"], name)
                        counts["fraRegistersChecked"] += 1
                else:
                    require(row["stderrSha256"] == empty, name)
            require(set(row) == keys, "unexpected retained fields: " + name)
        summary = receipt["engines"][engine]
        require(all(summary[k] == value for k, value in counts.items()) and
                summary["verifiedCoreDumps"] == sum(masks.values()) and
                summary["ignoreMaskCounts"] == {str(k): v for k, v in masks.items()}, "retained aggregates")
        totals[engine] = dict(**counts, coreExpectationsRetained=sum(masks.values()))
    require(len(safe["omittedStandaloneCores"]) == receipt["standaloneCoreFilesOmitted"], "standalone omissions")
    for entry in safe["omittedStandaloneCores"].values():
        require(set(entry) == {"bytes", "sha256"} and type(entry["bytes"]) is int and entry["bytes"] > 0
                and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]), "standalone omission identity")
    for path in (Path(__file__), NATIVE, CORE):
        require(sha(path.read_bytes()) == receipt["verifierSha256"][path.name], "retained verifier changed")
    return dict(status="passed", head=HEAD, checkout=receipt["checkout"], artifactId=receipt["artifactId"],
                receiptSha256=sha(receipt_path.read_bytes()), ledgerSha256=receipt["ledgerSha256"],
                engines=totals, corePayloadsRetained=False,
                scope="Safe ledger and checked-result expectations replayed. Original ZIP, core text/body, "
                      "raw diagnostics and complete package inventory were verified only by the original audit.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--native-receipt", type=Path)
    parser.add_argument("--verify-retained", action="store_true")
    parser.add_argument("--remove-original-after-retention", action="store_true")
    args = parser.parse_args()
    if args.verify_retained:
        require(not args.remove_original_after_retention and args.native_receipt is None,
                "retained verification does not use or remove original inputs")
        result = verify_retained(args.folder)
        (args.folder / (OUTPUT + "-public-retained.json")).write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))
        return
    result = audit(args.folder, args.native_receipt)
    (args.folder / (OUTPUT + "-public.json")).write_text(json.dumps(result, indent=2) + "\n")
    verify_retained(args.folder)
    if args.remove_original_after_retention:
        (args.folder / "public.zip").unlink()
        result["localOriginalZipRemoved"] = True
        (args.folder / (OUTPUT + "-public.json")).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
