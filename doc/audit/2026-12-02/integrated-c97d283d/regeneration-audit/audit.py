#!/usr/bin/env python3
"""Independently verify source-bound retained EM regeneration bytes.

The reviewed current scope remains 2,460 members and 34 EM archives. Artifact
identity is supplied explicitly from GitHub metadata; source bytes come from the
selected Git revision, never the mutable checkout. This does not import the
tested rebuild helper or packager, execute compiler code, or mutate ACK source.
"""

import argparse
import base64
from contextlib import contextmanager
from collections import Counter
import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import zipfile

EXPECTED_SOURCE_KINDS = {".c": 1862, ".e": 526, ".mod": 72}
PREFIX = "wasm/em-library-reproducibility/rebuild/"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def info(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def safe(name):
    p = PurePosixPath(name)
    return bool(name) and not p.is_absolute() and ".." not in p.parts and "\\" not in name and str(p) == name.rstrip("/")


def members_from_tar(data):
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            require(safe(member.name) and member.isfile(), "nonregular or unsafe tar member")
            require(member.name not in files, "duplicate tar member")
            value = archive.extractfile(member).read()
            require(len(value) == member.size, "tar length mismatch")
            files[member.name] = value
    return files


def parse_v7(data):
    """Return exact ordered V7 records and metadata-normalized bytes.

    Parse complete records without using the expected plan or compiler code.
    Only the historical timestamp/uid/gid and mode fields are normalized.
    """
    require(data[:2] == bytes((0x2c, 0xff)), "wrong V7 magic")
    normalized = bytearray(data)
    records, offset, padding = [], 2, 0
    while offset < len(data):
        require(offset + 26 <= len(data), "truncated V7 header")
        header = data[offset:offset + 26]
        length = int.from_bytes(header[22:24], "little") * 65536 + int.from_bytes(header[24:26], "little")
        end = offset + 26 + length
        require(end <= len(data), "truncated V7 body")
        body = data[offset + 26:end]
        records.append((header[:14], body))
        normalized[offset + 14:offset + 20] = bytes(6)
        normalized[offset + 20:offset + 22] = (0o644).to_bytes(2, "little")
        if length % 2:
            require(end < len(data) and data[end] == 0, "missing or nonzero V7 odd padding")
            padding += 1
            end += 1
        offset = end
    require(offset == len(data), "V7 trailing data")
    return records, bytes(normalized), padding


def inventory(rows):
    paths = [row["path"] for row in rows]
    require(len(paths) == len(set(paths)), "duplicate inventory path")
    return {row["path"]: row for row in rows}


class SelectedInputs:
    def __init__(self, files):
        self.files = files

    def read(self, name):
        return self.files[name]

    def namelist(self):
        return list(self.files)


def load_selected_inputs(path, expected_sha256, revision):
    require(re.fullmatch(r"[0-9a-f]{64}", expected_sha256 or "") is not None,
            "expected a complete selected-input bundle SHA256")
    require(info(path.read_bytes())["sha256"] == expected_sha256, "selected-input bundle hash differs")
    entries = {}
    with tarfile.open(path, "r:xz") as tar:
        for member in tar:
            require(member.isfile() and safe(member.name) and member.name not in entries,
                    "unsafe/duplicate selected-input bundle member")
            value = tar.extractfile(member).read()
            require(len(value) == member.size, "selected-input member length differs")
            entries[member.name] = value
    index = json.loads(entries.pop("index.json"))
    require(index["schemaVersion"] == 1 and index["sourceRevision"] == revision,
            "selected-input source/schema differs")
    files = index["files"]
    require(files and len(files) == len({row["path"] for row in files})
            and info(canonical_json(files))["sha256"] == index["inventorySha256"],
            "selected-input inventory differs")
    require(set(entries) == {"blobs/" + row["sha256"] for row in files},
            "selected-input blob membership differs")
    selected = {}
    for row in files:
        require(safe(row["path"]) and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None,
                "unsafe selected-input path/hash")
        value = entries["blobs/" + row["sha256"]]
        require(info(value) == {k: row[k] for k in ("bytes", "sha256")},
                "selected-input bytes differ")
        selected[row["path"]] = value
    require(index["entryCount"] == len(selected) and index["uniqueBlobs"] == len(entries)
            and index["expandedBytes"] == sum(len(v) for v in selected.values()),
            "selected-input counts differ")
    return SelectedInputs(selected), index


@contextmanager
def open_inputs(args, report):
    if args.artifact is not None:
        require(re.fullmatch(r"[0-9a-f]{64}", args.artifact_sha256 or "") is not None,
                "expected a complete artifact SHA256")
        require(all(type(v) is int and v > 0 for v in (args.artifact_bytes, args.run_id, args.artifact_id)),
                "invalid artifact metadata")
        artifact = args.artifact.read_bytes()
        require(info(artifact) == {"bytes": args.artifact_bytes, "sha256": args.artifact_sha256},
                "wrong outer artifact")
        report["artifact"] = info(artifact)
        report["inputKind"] = "actions-zip"
        del artifact
        with zipfile.ZipFile(args.artifact) as archive:
            require(archive.testzip() is None, "outer ZIP CRC failure")
            yield archive
    else:
        selected, index = load_selected_inputs(args.bundle, args.bundle_sha256, args.revision)
        for argument, key in (("run_id", "runId"), ("job_id", "jobId"), ("artifact_id", "artifactId")):
            supplied = getattr(args, argument)
            require(supplied is None or supplied == index[key], "selected-input workflow/artifact metadata differs")
            report[key] = index[key]
        require(args.artifact_sha256 is None or args.artifact_sha256 == index["artifact"]["sha256"],
                "selected-input original artifact hash differs")
        require(args.artifact_bytes is None or args.artifact_bytes == index["artifact"]["bytes"],
                "selected-input original artifact size differs")
        report["artifact"] = index["artifact"]
        report["inputKind"] = "selected-input-bundle"
        report["inputBundle"] = {**info(args.bundle.read_bytes()), "originalOuterZipReopened": False,
                                 "entryCount": index["entryCount"], "uniqueBlobs": index["uniqueBlobs"]}
        yield selected


def preserve_selected_inputs(args, archive, used, report):
    rows = [{"path": name, **identity} for name, identity in sorted(used.items())]
    blobs = {}
    for row in rows:
        value = archive.read(row["path"])
        require(info(value) == {k: row[k] for k in ("bytes", "sha256")},
                "selected input changed before preservation")
        require(row["sha256"] not in blobs or blobs[row["sha256"]] == value,
                "contradictory equal-hash selected input")
        blobs[row["sha256"]] = value
    index = {
        "schemaVersion": 1, "sourceRevision": args.revision,
        "runId": report["runId"], "jobId": report["jobId"], "artifactId": report["artifactId"],
        "artifact": report["artifact"], "entryCount": len(rows), "uniqueBlobs": len(blobs),
        "expandedBytes": sum(row["bytes"] for row in rows),
        "uniqueInputBytes": sum(len(v) for v in blobs.values()),
        "inventorySha256": info(canonical_json(rows))["sha256"], "files": rows,
    }
    bundle = args.output / "retained-inputs.tar.xz"
    with tarfile.open(bundle, "w:xz", format=tarfile.PAX_FORMAT) as tar:
        for name, value in [("index.json", canonical_json(index) + b"\n"),
                            *(("blobs/" + key, value) for key, value in sorted(blobs.items()))]:
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = len(value), 0o644, 0
            tar.addfile(member, io.BytesIO(value))
    identity = info(bundle.read_bytes())
    reopened, reopened_index = load_selected_inputs(bundle, identity["sha256"], args.revision)
    require(reopened_index == index and set(reopened.namelist()) == set(used), "selected-input readback inventory differs")
    for name in used:
        require(reopened.read(name) == archive.read(name), "selected-input readback bytes differ: " + name)
    (args.output / "retained-inputs.json").write_text(json.dumps(index, sort_keys=True, indent=2) + "\n")
    report["retainedInputs"] = {
        "path": bundle.name, **identity, "entryCount": len(rows), "uniqueBlobs": len(blobs),
        "expandedBytes": index["expandedBytes"], "uniqueInputBytes": index["uniqueInputBytes"],
        "inventorySha256": index["inventorySha256"], "allConsumedInputsPreserved": True,
        "allSelectedBytesReadbackVerified": True,
        "format": "Deterministic xz-compressed POSIX tar with regular content-addressed blobs and a path index",
        "scope": "All artifact entries actually consumed by this regeneration verifier; not the whole Actions ZIP",
    }


def audit(args, report):
    require(re.fullmatch(r"[0-9a-f]{40}", args.revision) is not None, "expected a complete source SHA")
    resolved = subprocess.check_output(["git", "-C", str(args.repository), "rev-parse", args.revision + "^{commit}"], text=True).strip()
    require(resolved == args.revision, "source does not resolve to the requested commit")
    used = {}
    with open_inputs(args, report) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and all(safe(n) for n in names), "unsafe/duplicate input paths")

        def read(name):
            data = z.read(name)
            used[name] = info(data)
            return data

        def local(name):
            return read(PREFIX + name)

        summary = json.loads(local("summary.json"))
        plan = json.loads(local("plan.json"))
        manifest_bytes = local("baseline/manifest.json")
        filesystem_bytes = local("baseline/filesystem.json")
        require(manifest_bytes == read("wasm/package/manifest.json"), "baseline/current manifest changed")
        require(filesystem_bytes == read("wasm/package/filesystem.json"), "baseline/current filesystem changed")
        manifest, filesystem = json.loads(manifest_bytes), json.loads(filesystem_bytes)
        require(summary["status"] == "passed" and summary["errors"] == [], "rebuild did not pass")
        require(summary["source"]["revision"] == manifest["source"]["revision"] == args.revision, "source mismatch")
        require(summary["source"]["dirty"] is False and summary["source"]["changedPaths"] == [] and manifest["source"]["dirty"] is False, "dirty recorded source")
        require(summary["source"]["sha256"] == manifest["source"]["sourceTreeSha256"], "source inventory mismatch")
        require(summary["plan"] == used[PREFIX + "plan.json"], "plan digest mismatch")
        require(summary["preflightInputs"]["manifest"] == info(manifest_bytes), "preflight manifest mismatch")
        for entry in manifest["files"]:
            if entry["path"] == "filesystem.json":
                require(info(filesystem_bytes) == {k: entry[k] for k in ("bytes", "sha256")}, "filesystem manifest hash mismatch")
                break
        else:
            raise ValueError("filesystem not declared in manifest")
        payloads = {row["path"]: base64.b64decode(row["data"], validate=True) for row in filesystem["files"]}
        require(len(payloads) == len(filesystem["files"]), "duplicate package payload")
        payload_inventory = inventory(manifest["filesystemInventory"])
        em_pattern = re.compile(r"/ack/share/ack/(em22|em24|em44|emvm)/[^/]+\.a")
        expected_virtual = {name for name in payloads if em_pattern.fullmatch(name)}
        archives, members, outputs = plan["archives"], plan["members"], plan["outputs"]
        require(plan["platforms"] == ["em22", "em24", "em44", "emvm"], "unexpected EM platform list")
        require(len(members) == 2460 and len(archives) == 34 and len(outputs) == len(set(outputs)) == 2528, "wrong regeneration scope")
        raw_names = {a["raw"] for a in archives}
        staged_names = {a["staged"] for a in archives}
        require(len(raw_names) == len(staged_names) == len(expected_virtual) == 34, "duplicate archive path")
        require({a["virtual"] for a in archives} == expected_virtual, "omitted/extra packaged EM archive")
        require(set(outputs) == set(members) | raw_names | staged_names, "selected output scope mismatch")
        require(summary["invalidationTargets"] == summary["invalidated"] == outputs and summary["allAbsentAfterInvalidation"] is True, "invalidation receipt mismatch")
        source_kinds = Counter(PurePosixPath(m["source"]).suffix for m in members.values())
        require(source_kinds == EXPECTED_SOURCE_KINDS, "reviewed member language scope changed")
        require(summary["counts"] == {"archives": 34, "archivesPassed": 34, "invalidatedOutputs": 2528, "memberSourceKinds": dict(source_kinds), "members": 2460, "membersEqual": 2460}, "summary counts mismatch")
        require(set().union(*(set(a["members"]) for a in archives)) == set(members), "unarchived/unknown member")
        require(sum(len(a["members"]) for a in archives) == len(members), "unexpected shared or repeated member")

        snapshot_bytes = local("baseline/native-members-and-archives.tar.gz")
        after_bytes = local("outputs-after-attempt.tar.gz")
        archive_bytes = local("rebuilt-archives.tar.gz")
        after_inventory_bytes = local("outputs-after-attempt.json")
        require(info(snapshot_bytes) == summary["baselineSnapshot"], "baseline snapshot hash mismatch")
        require(info(after_bytes) == summary["retainedAfterAttempt"]["archive"], "after snapshot hash mismatch")
        require(info(archive_bytes) == summary["rebuiltArchives"], "archive snapshot hash mismatch")
        require(info(after_inventory_bytes) == summary["retainedAfterAttempt"]["inventory"], "after inventory hash mismatch")
        require(summary["retainedAfterAttempt"]["files"] == 2528 and summary["retainedAfterAttempt"]["missing"] == 0 and summary["retainedAfterAttempt"]["errors"] == [], "incomplete after snapshot")
        baseline = members_from_tar(snapshot_bytes)
        after = members_from_tar(after_bytes)
        rebuilt = members_from_tar(archive_bytes)
        require(set(baseline) == set(members) | raw_names and set(after) == set(outputs) and set(rebuilt) == raw_names, "snapshot member set mismatch")
        require({n: info(b) for n, b in after.items()} == json.loads(after_inventory_bytes), "after bytes disagree with inventory")
        require(set(summary["before"]) == set(outputs), "before inventory scope mismatch")
        for n, b in baseline.items():
            require(info(b) == summary["before"][n], "baseline byte hash mismatch " + n)
        member_rows = {r["path"]: r for r in summary["memberComparisons"]}
        require(len(member_rows) == len(summary["memberComparisons"]) == len(members) and set(member_rows) == set(members), "member comparison membership mismatch")
        for n in members:
            require(baseline[n] == after[n], "regenerated member differs " + n)
            require(member_rows[n] == {"path": n, "equal": True, "before": info(baseline[n]), "after": info(after[n])}, "member comparison record mismatch")

        archive_rows = {r["path"]: r for r in summary["archiveComparisons"]}
        baseline_rows = {r["path"]: r for r in summary["baselineArchives"]}
        require(set(archive_rows) == set(baseline_rows) == raw_names and len(summary["archiveComparisons"]) == len(summary["baselineArchives"]) == 34, "archive comparison membership mismatch")
        archive_audit = []
        for a in archives:
            n, staged, virtual = a["raw"], a["staged"], a["virtual"]
            require(safe(n) and safe(staged), "unsafe planned archive path")
            require(staged == ".obj/wasm/native/staging/" + virtual.removeprefix("/ack/"), "virtual/staged mapping mismatch")
            require(a["platform"] == em_pattern.fullmatch(virtual)[1], "archive platform mismatch")
            require(after[n] == after[staged] == rebuilt[n], "rebuilt raw/staged/snapshot bytes differ")
            require(summary["before"][n] == summary["before"][staged], "recorded original raw/staged bytes differ")
            expected = [(PurePosixPath(m).name.encode("ascii")[:14].ljust(14, b"\0"), baseline[m]) for m in a["members"]]
            results = [parse_v7(b) for b in (baseline[n], after[n], after[staged], rebuilt[n], payloads[virtual])]
            require(all(r[0] == expected for r in results), "V7 member name/order/size/content mismatch")
            require(all(r[1] == payloads[virtual] for r in results), "normalized original/rebuilt/packaged archive differs")
            expected_payload = {k: payload_inventory[virtual][k] for k in ("bytes", "sha256")}
            require(info(payloads[virtual]) == expected_payload, "EM payload manifest hash mismatch")
            require(payload_inventory[virtual]["nativeSha256"] == info(baseline[n])["sha256"], "EM payload native hash mismatch")
            require(baseline_rows[n] == {"path": n, **info(baseline[n]), "members": len(expected), "zeroPaddingBytes": results[0][2]}, "baseline structure record mismatch")
            require(archive_rows[n] == {"path": n, "virtual": virtual, "passed": True, "members": len(expected), "zeroPaddingBytes": results[1][2], "rawEqual": baseline[n] == after[n], "normalizedEqual": True, "packagedEqual": True, "stagedEqualsRaw": True, "before": info(baseline[n]), "after": info(after[n]), "normalized": info(payloads[virtual])}, "archive comparison record mismatch")
            archive_audit.append({"path": virtual, "platform": a["platform"], "members": len(expected), "zeroPaddingBytes": results[0][2], "original": info(baseline[n]), "regenerated": info(after[n]), "normalized": expected_payload})

        native_before_bytes, native_after_bytes = local("native-before.json"), local("native-after.json")
        require(info(native_before_bytes) == summary["nativeInventory"] and info(native_after_bytes) == summary["nativeAfter"]["inventory"], "native inventory file hash mismatch")
        before_inv, after_inv = json.loads(native_before_bytes), json.loads(native_after_bytes)
        for value in (before_inv, after_inv):
            require(value["fileCount"] == len(value["files"]) == 646 and value["sha256"] == info(canonical_json(value["files"]))["sha256"], "native inventory fingerprint mismatch")
        require(before_inv["sha256"] == manifest["native"]["toolchainSha256"] == summary["nativeBefore"]["sha256"], "original staging/package mismatch")
        require(after_inv["sha256"] == summary["nativeAfter"]["sha256"], "new staging/summary mismatch")
        old, new = inventory(before_inv["files"]), inventory(after_inv["files"])
        require(set(old) == set(new), "staged membership changed")
        changed = sorted(name for name in old if old[name] != new[name])
        expected_changed = sorted(a["virtual"].removeprefix("/ack/") for a in archives)
        require(changed == expected_changed == summary["nativeAfter"]["changedRawArchives"], "unexpected native staging difference")
        for a in archives:
            p = a["virtual"].removeprefix("/ack/")
            require({k: old[p][k] for k in ("bytes", "sha256")} == info(baseline[a["raw"]]), "native baseline archive hash mismatch")
            require({k: new[p][k] for k in ("bytes", "sha256")} == info(after[a["raw"]]), "native regenerated archive hash mismatch")
            require({k: v for k, v in old[p].items() if k != "sha256"} == {k: v for k, v in new[p].items() if k != "sha256"}, "archive non-hash inventory fields changed")

        graph_bytes = local("rebuild.ninja")
        require(info(graph_bytes) == {k: summary["rebuildGraph"][k] for k in ("bytes", "sha256")}, "projected graph hash mismatch")
        nodes, current = {}, None
        for line in graph_bytes.decode().splitlines():
            if line.startswith("build "):
                left, sep, right = line[6:].partition(" :rule ")
                require(sep and " " not in left and left not in nodes, "unexpected selected graph rule")
                current = left
                nodes[left] = {"dependencies": right.split(), "recipe": None}
            elif line.startswith(" command="):
                require(current is not None and nodes[current]["recipe"] is None and line.startswith(" command= sh "), "unexpected selected graph command")
                nodes[current]["recipe"] = line.removeprefix(" command= sh ")
            elif not line.strip() or line.startswith(" description=") or line == "include build/ab.ninja":
                pass
            else:
                raise ValueError("unexpected projected graph line")
        expected_recipes = {n: m["recipe"] for n, m in members.items()}
        for a in archives:
            expected_recipes[a["raw"]] = a["recipe"]
            expected_recipes[a["staged"]] = a["exportRecipe"]
            require(nodes[a["staged"]]["dependencies"] == [a["raw"]], "wrong staged export dependency")
            require({n for n in nodes[a["raw"]]["dependencies"] if n.endswith(".o")} == set(a["members"]), "archive dependency membership mismatch")
        require(set(nodes) == set(outputs) and {n: row["recipe"] for n, row in nodes.items()} == expected_recipes, "projected rule/recipe set mismatch")
        require(len(set(expected_recipes.values())) == 2528 and set(expected_recipes.values()) == set(plan["recipes"]), "recipe inventory mismatch")
        dependencies = set().union(*(set(n["dependencies"]) for n in nodes.values()))
        protected = dependencies | set(plan["recipes"]) | {plan["graph"], "build/ab.ninja"}
        protected -= set(outputs)
        require(protected == set(plan["protectedInputs"]) and len(protected) == 3466, "protected-input scope mismatch")
        require(not set(outputs) & protected and not set(outputs) & {r["source"] for r in members.values()}, "overlapping input/output scope")
        require(plan["protectedInputs"][plan["graph"]] == summary["preflightInputs"]["graph"], "original graph identity changed")
        for recipe, value in plan["recipes"].items():
            require(plan["protectedInputs"][recipe] == value, "recipe/protected identity mismatch")
        for n, row in members.items():
            cmd = row["command"]
            require(row["source"] in nodes[n]["dependencies"] and row["source"] in protected, "member source not protected dependency")
            require(cmd[:2] == ["ACKDIR=.obj/wasm/native/staging", ".obj/wasm/native/staging/bin/ack"] and cmd[-1] == row["source"] and cmd.count("-o") == 1 and cmd[cmd.index("-o") + 1] == n and "-c" in cmd and [x for x in cmd if x in {"-mem22", "-mem24", "-mem44", "-memvm"}] == ["-m" + row["platform"]], "unexpected compiler command")

        require(len(summary["commands"]) == 3, "wrong command receipt count")
        targets = sorted(staged_names)
        for index, name in enumerate(("preflight.log", "rebuild-preview.log", "rebuild.log")):
            command = summary["commands"][index]
            data = local(name)
            require(command["log"] == name and command["exitCode"] == 0 and command["timedOut"] is False and info(data) == command["output"], "failed/mismatched command receipt")
            graph = plan["graph"] if index == 0 else summary["rebuildGraph"]["path"]
            flags = ["-n", "-v"] if index < 2 else ["-v"]
            require(command["argv"] == [summary["ninja"]["path"], "-f", graph, "-j", "4", *flags, *targets], "unexpected command argv")
            require(command["environment"]["LC_ALL"] == "C" and command["environment"]["NINJA_STATUS"] == "[%f/%t] ", "unexpected command environment")
            if index == 0:
                require(data == b"ninja: no work to do.\n", "original complete graph had pending work")
                continue
            require(command["environment"]["TMP"] == command["environment"]["TMPDIR"] and command["environment"]["TMP"].endswith("/different-compiler-temporaries") and command["environment"]["TMP"] != summary["commands"][0]["environment"]["TMP"], "temporary directory was not changed")
            steps, diagnostics = [], []
            for line in data.decode().splitlines():
                m = re.fullmatch(r"\[(\d+)/(\d+)\] sh (\S+)", line)
                if m:
                    steps.append((int(m[1]), int(m[2]), m[3]))
                else:
                    require(index == 2 and not line.startswith("["), "unexpected preview/progress line")
                    diagnostics.append(line)
            require(len(steps) == 2528 and [r[0] for r in steps] == list(range(1, 2529)) and all(r[1] == 2528 for r in steps) and Counter(r[2] for r in steps) == Counter(plan["recipes"].keys()), "scheduled/executed recipe progress mismatch")
        require(summary["scheduledRecipes"] == summary["executedRecipes"] == 2528 and summary["freshRegenerationProven"] is True, "recipe summary mismatch")

        # Verify available protected bytes against pinned Git objects; generated
        # inputs and host executables are explicitly inventory-only below.
        tree = subprocess.check_output(["git", "-C", str(args.repository), "ls-tree", "-rz", args.revision])
        objects = {}
        for record in tree.split(b"\0"):
            if not record:
                continue
            fields, name = record.split(b"\t", 1)
            mode, kind, oid = fields.decode().split()
            if kind == "blob":
                objects[name.decode()] = oid
        git_checks = []
        for name in sorted(protected & set(objects)):
            body = subprocess.check_output(["git", "-C", str(args.repository), "cat-file", "blob", objects[name]])
            require(info(body) == plan["protectedInputs"][name], "tracked protected bytes differ " + name)
            git_checks.append({"path": name, **info(body)})
        for name, record in (("scripts/test-em-library-rebuild.py", summary["test"]), ("scripts/build-wasm.py", summary["normalizer"])):
            body = subprocess.check_output(["git", "-C", str(args.repository), "cat-file", "blob", objects[name]])
            require(info(body) == {k: record[k] for k in ("bytes", "sha256")}, "recorded test/normalizer differs from exact Git source")
        staged_protected = []
        for name in sorted(protected):
            prefix = ".obj/wasm/native/staging/"
            if name.startswith(prefix):
                p = name.removeprefix(prefix)
                require(p in old and {k: old[p][k] for k in ("bytes", "sha256")} == plan["protectedInputs"][name], "protected/native inventory mismatch")
                require(old[p] == new[p], "protected native inventory changed")
                staged_protected.append(name)

        report["source"] = {"revision": args.revision, "gitTree": subprocess.check_output(["git", "-C", str(args.repository), "rev-parse", args.revision + "^{tree}"]).decode().strip(), "sourceInventorySha256FromManifest": manifest["source"]["sourceTreeSha256"]}
        report["verified"] = {"members": 2460, "archives": 34, "scheduledRecipes": 2528, "executedRecipes": 2528, "baselineSnapshotFiles": len(baseline), "postRebuildSnapshotFiles": len(after), "rebuiltArchiveSnapshotFiles": len(rebuilt), "projectedGraphNodes": len(nodes), "protectedInputInventoryRecords": len(protected), "protectedTrackedGitBlobsRehashed": len(git_checks), "protectedNativeInventoryRecordsBound": len(staged_protected), "nativeInventoryFiles": 646, "changedRawNativeArchives": len(changed), "sourceKinds": dict(source_kinds), "zeroPaddingBytesPerCompleteArchiveSet": sum(a["zeroPaddingBytes"] for a in archive_audit)}
        report["archives"] = archive_audit
        report["protectedTrackedInputs"] = git_checks
        report["retainedEntryIdentities"] = used
        if args.bundle is not None:
            require(set(used) == set(names), "preserved bundle contains unconsumed inputs")
        if args.preserve_inputs:
            preserve_selected_inputs(args, z, used, report)
        report["status"] = "passed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--artifact", type=Path)
    inputs.add_argument("--bundle", type=Path, help="preserved selected-input tar.xz for replay")
    parser.add_argument("--bundle-sha256", help="expected preserved bundle hash from the immutable evidence record")
    parser.add_argument("--preserve-inputs", action="store_true", help="save and read back every consumed artifact entry")
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--revision", required=True, help="complete reviewed Git source SHA")
    parser.add_argument("--artifact-sha256", help="expected GitHub artifact digest")
    parser.add_argument("--artifact-bytes", type=int, help="expected GitHub artifact size")
    parser.add_argument("--run-id", type=int)
    parser.add_argument("--artifact-id", type=int)
    parser.add_argument("--job-id", type=int)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent, help="audit output directory")
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {
        "schemaVersion": 2, "status": "running",
        "auditedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "runId": args.run_id, "jobId": args.job_id, "artifactId": args.artifact_id,
        "expectedSource": args.revision,
        "verifier": {"file": Path(__file__).name, **info(Path(__file__).read_bytes())},
        "expectedScope": {"members": 2460, "archives": 34, "recipes": 2528,
                          "memberSourceKinds": EXPECTED_SOURCE_KINDS},
        "scope": "Independent verification of retained exact-source EM regeneration bytes and receipts; no new compiler execution",
        "limits": [
            "Fresh library regeneration uses retained native tools and generated Algol sources; this is not fresh bootstrap, whole-package, debug-build or cross-host reproducibility.",
            "The original complete native graph, generated recipe bodies, generated headers and native executables are not retained here. The projected graph, plan and native inventories are internally cross-checked; available tracked protected inputs are independently rehashed from exact Git source.",
            "The initial staged archive equality and output invalidation absence are recorded observations. Original raw archive bytes and all regenerated raw/staged archive bytes are independently retained and checked.",
            "The manifest source-inventory digest is cross-checked with regeneration receipts but not recomputed across the entire repository by this verifier; the separate package audit owns that check.",
            "This verifier checks the supplied pinned artifact or its independently hash-identified selected-input bundle; it does not qualify unrelated runtime/browser rows or later source revisions. Replaying a selected bundle does not re-open the original outer Actions ZIP."
        ],
    }
    try:
        audit(args, report)
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
    args.output.mkdir(parents=True, exist_ok=True)
    report_path = args.output / "report.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "error": report.get("error"), "verified": report.get("verified"), "report": str(report_path)}, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
