#!/usr/bin/env python3
"""Audit the public CIF/CUF evidence for ACK #365 from the original Actions ZIP.

Run from the repository root. The input folder holds metadata.json and public.zip.
Only aggregate results and a whitelist of numeric and hashed fields are retained.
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
NATIVE = HERE / "verify-em64-integer-float-native.py"
CORE = Path("doc/audit/2026-12-13/verify-em64-ciu-corrected-public.py")
native, previous = runpy.run_path(str(NATIVE)), runpy.run_path(str(CORE))
sha, digest, require, git = (native[k] for k in ("sha", "digest", "require", "git"))
HEAD = "43dbe8b8d5b81f66382e52811fa1d7e5b69a3aab"
CHECKOUT = "f1a7d07435c1abfa18c730cc4af2aa39047f47c4"
TREE = "8234011b8c78cc3270e6def467912de85f922091"
SUITE = "em64-integer-float"
CONTROLS = {"oracle-rejects-wrong-status-and-bytes",
            "oracle-rejects-missing-corrupt-or-extra-core-and-wrong-trap",
            "oracle-rejects-wrong-ignore-mask", "fresh-state-after-interpreter-refusal",
            "fresh-files-and-repeat-on-one-runner"}
# Independent clean Linux replay at HEAD. Exclude host paths, tool hashes and diagnostics.
REFERENCE = {"fixtures": "a060a2141487900428875c8d733f56dadbc8b2fb2a417592d8e80411a234d81c",
             "runtimeCases": "e864e7101373bf9611034e6fb115ee01493069e8c55d30ce7be0aca2e0195eb2",
             "oracles": "d2e0c6a2344906b16ae133bbc18432cf87b3f2594a7bae12390ee85c67e5d875"}


def verify_origin(meta, archive):
    job, artifact, run = meta["job"], meta["artifact"], meta["runId"]
    source = artifact["workflow_run"]
    require(job["name"] == "multi-language-cpm" and source["id"] == job["run_id"] == run and
            source["repository_id"] == source["head_repository_id"] == 1476300213 and
            source["head_sha"] == HEAD and artifact["name"] == "ack-wasm-targets-" + CHECKOUT,
            "Wasm workflow or artifact identity")
    with archive.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    require(archive.stat().st_size == artifact["size_in_bytes"] and
            "sha256:" + checksum == artifact["digest"], "original ZIP size or digest")
    require(native["tree"](HEAD) == native["tree"](CHECKOUT) == TREE and
            "parent " + HEAD in git("cat-file", "commit", CHECKOUT).decode().splitlines(),
            "reviewed and tested Git revisions")
    require(git("show", HEAD + ":" + CORE.as_posix()) == CORE.read_bytes(), "historical core verifier")
    workflow = git("show", HEAD + ":.github/workflows/wasm.yml").decode()
    gates = [part.splitlines()[0] for part in workflow.split("      - name: ")[1:]
             if "scripts/test-wasm-em64.py" in part]
    require(len(set(gates)) == 13 and all(sum(s["name"] == name and s["conclusion"] == "success"
            for s in job["steps"]) == 1 for name in gates), "required exact64 steps")
    return dict(runId=run, jobId=job["id"], widerJobConclusion=job.get("conclusion"),
                verifiedSteps=gates, artifactId=artifact["id"], artifactName=artifact["name"],
                archiveBytes=archive.stat().st_size, archiveSha256=checksum)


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
                len(obs["workers"]) >= 624 and len(set(obs["workers"])) == 1 and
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
        if "expectFraWarning" in contract:
            warned = b"Returned function result may be garbled" in messages
            require(warned is contract["expectFraWarning"], label)
            item["fraWarning"] = warned
            counts["fraWarningsChecked"] += 1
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
    require(counts == dict(executedCases=624, refusedEm24Cases=312, fraWarningsChecked=10,
                            stackDepthsChecked=372, fraRegistersChecked=12) and
            masks == {0: 402, 1024: 24} and
            result["summary"] == dict(executedCases=624, refusedEm24Cases=312, controls=5),
            "engine totals")
    return dict(**counts, controls=5, verifiedCoreDumps=sum(masks.values()), ignoreMaskCounts=masks,
                version=engine["version"]), safe


def audit(folder, reference=None):
    meta = json.loads((folder / "metadata.json").read_bytes())
    archive = folder / "public.zip"
    origin = verify_origin(meta, archive)
    source_hash, count = native["inventory"](HEAD)
    source = dict(repository="https://github.com/CrispStrobe/ack", revision=CHECKOUT,
                  dirty=False, changedPaths=[], sha256=source_hash,
                  excludedPaths=[".obj", ".ninja_log", "compile_commands.json", "bdos.img"])
    if reference:
        ref = json.loads(reference.read_bytes())
        require(ref["status"] == "passed" and ref["head"] == HEAD and ref["tree"] == TREE
                and ref["checkout"] == CHECKOUT and ref["sourceInventorySha256"] == source_hash
                and set(ref["profiles"]) == {"32", "64"}
                and ref["fixturesSha256"] == REFERENCE["fixtures"]
                and ref["runtimeContractsSha256"] == REFERENCE["runtimeCases"], "native comparison")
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
        omitted = {name: sha(z.read(name)) for name in names if PurePosixPath(name).name == "int.core"}
        require(not any(n.startswith("wasm/" + directory) for n in omitted), "unexpected native dump")
    safe = dict(entries=ledger, omittedStandaloneCores=omitted, engines=evidence,
                runtimeCases=report["runtimeCases"], nativeTools=report["tools"])
    retained = folder / (SUITE + "-public-ledger.json.gz")
    retained.write_bytes(gzip.compress(json.dumps(safe, sort_keys=True, separators=(",", ":")).encode(), mtime=0))
    return dict(schemaVersion=1, status="passed", repository="CrispStrobe/ack", pullRequest=365,
                head=HEAD, checkout=CHECKOUT, tree=TREE, **origin, sourceInventorySha256=source_hash,
                sourceFiles=count, package=package, packageEntries=entries, packageZipSha256=packed_sha,
                harness=harness, inputsPerBrowser=len(inputs), native=summary, engines=hosts,
                referenceDigests=REFERENCE, nativeReceiptSha256=sha(reference.read_bytes()) if reference else None,
                verifierSha256={p.name: sha(p.read_bytes()) for p in (Path(__file__), CORE, NATIVE)},
                ledger=retained.name, ledgerSha256=sha(retained.read_bytes()), corePayloadsRetained=False,
                standaloneCoreFilesOmitted=len(omitted), distinctCoreResultsChecked=4*426,
                scope="CIF/CUF public EM22 and EM44 execution, EM24 API refusal and 13 exact64 step outcomes. "
                      "The wider Wasm job has a separate conclusion.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--native-receipt", type=Path)
    args = parser.parse_args()
    result = audit(args.folder, args.native_receipt)
    (args.folder / (SUITE + "-public.json")).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
