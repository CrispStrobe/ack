#!/usr/bin/env python3
"""Audit and preserve actual Occam CI observations against pinned Git source.

This adapts the reviewed #111 archive replay for an explicitly identified Actions
ZIP or its preserved per-target bundles. It runs the reviewed receipt verifier
and optional corruption controls; no compiler or target runtime is executed.
"""

import argparse
import datetime
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile

sys.dont_write_bytecode = True
TARGETS = ("em22", "em24", "em44", "emvm", "linux386", "linux68k", "linuxmips", "linuxppc")
EXPECTED_COUNTS = {target: {"rows": 46 if target == "emvm" else 48 if target in ("linux68k", "linuxppc") else 44,
                           "executions": 32 if target == "emvm" else 34 if target in ("linux68k", "linuxppc") else 30,
                           "files": 2} for target in TARGETS}
# These reviewed harness bytes are unchanged from #111 at 7ac588f5 through
# integrated c97d283d. A changed verifier/fixture writer requires another review.
HARNESS_HASHES = {
    "scripts/test-occam-runtime.py": "7dcac598096cc242e5de829d605ee32913ab639e7577f16670a50404c6b6ea5b",
    "scripts/occam_runtime_evidence.py": "5629ffb14877f44dfcc30890b4fc7cc29dc9e62b8c097b04f28e2046a803f5a3",
    "tests/occam/retained-evidence.py": "f57d70d4c44080f374195dc226efcb68e3c0b7b96a5c63343dce71f074c0951a",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def info(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def safe(name):
    path = PurePosixPath(name)
    return bool(name) and not path.is_absolute() and ".." not in path.parts and "\\" not in name and str(path) == name.rstrip("/")


def file_info(path):
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            count += len(chunk)
    return {"bytes": count, "sha256": digest.hexdigest()}


def git(args, *command):
    return subprocess.check_output(["git", "-C", str(args.repository), *command])


def expected_sources(target, paths):
    selected = {"build.py", "plat/build.py", "lib/descr/fe", "scripts/test-occam-runtime.py",
                "scripts/occam_runtime_evidence.py"}
    selected |= {p for p in paths if PurePosixPath(p).parent == PurePosixPath("h")
                 and PurePosixPath(p).match("ocm_*.h")}
    directories = {"lang/occam/comp", "lang/occam/lib", "lang/occam/headers", "tests/occam"}
    if target == "linuxmips":
        selected |= {"mach/proto/mcg/parse_em.c", "mach/proto/mcg/procedure.h",
                     "mach/proto/mcg/pass_prologueepilogue.c", "mach/mips/mcg/table", "mach/mips/mcg/platform.c"}
    if target == "linux68k":
        selected |= {"plat/linux68k/build.py", "mach/m68020/ncg/table", "mach/m68020/libem/rck.s"}
    if target.startswith("em"):
        selected |= {"h/em_mon.h", "plat/em/libsys/fcntl.c", "plat/em/libsys/_fcntl.e",
                     "plat/em/libsys/open.c", "plat/em/libsys/_open.e"}
        directories.add("modules/src/em_hostio")
        if target == "emvm":
            directories.add("util/emvm")
        else:
            selected |= {"util/int/m_hostio.c", "util/int/moncalls.c", "util/int/m_ioctl.c"}
    selected |= {p for p in paths if str(PurePosixPath(p).parent) in directories}
    return selected


def expected_stages(target):
    selected = {"bin/ack", "lib/ack/em_occam", "lib/ack/cpp.ansi", "lib/ack/em_opt",
                "share/ack/descr/fe", f"share/ack/descr/{target}"}
    if target.startswith("em"):
        selected |= {"lib/ack/em_ass", "lib/ack/em_encode"}
        selected |= {f"share/ack/{target}/{name}" for name in ("liboccam.a", "libc.a", "libsys.a", "libend.a", "c-ansi.m")}
        selected |= ({"share/ack/emvm/include/ack/fcntl.h"} if target == "emvm" else
                     {"share/ack/em/include/ack/fcntl.h", "share/ack/em/include/em_mon.h"})
    else:
        backend = "mcg" if target == "linuxmips" else "ncg"
        selected |= {"bin/aelflod", "lib/ack/em_led", f"lib/ack/{target}/{backend}", f"lib/ack/{target}/as"}
        if target in ("linuxmips", "linuxppc"):
            selected.add(f"lib/ack/{target}/top")
        selected |= {f"share/ack/{target}/{name}" for name in
                     ("liboccam.a", "libc.a", "libem.a", "libsys.a", "libend.a", "boot.o", "c-ansi.o")}
    selected |= {f"share/ack/include/occam/{name}.ocm" for name in ("dec", "printd", "prints")}
    return selected


def bundle_files(base, record, target):
    require(safe(record["archive"]), "unsafe bundle archive path")
    archive = base / record["archive"]
    require(not archive.is_symlink() and archive.resolve().is_relative_to(base.resolve()), "escaping bundle archive")
    require(file_info(archive) == {k: record[k] for k in ("bytes", "sha256")}, "bundle identity mismatch: " + target)
    files = {}
    with tarfile.open(archive, "r:xz") as tar:
        for member in tar:
            require(member.isfile() and safe(member.name) and member.name.startswith(target + "/"), "unsafe bundle member")
            require(member.name not in files, "duplicate bundle member")
            files[member.name] = tar.extractfile(member).read()
    require({name: info(data) for name, data in files.items()} == record["files"], "bundle file inventory mismatch")
    return files


def preserve_bundle(directory, target, files):
    destination = directory / "bundles" / (target + ".tar.xz")
    destination.parent.mkdir(exist_ok=True)
    with tarfile.open(destination, "w:xz", format=tarfile.PAX_FORMAT) as tar:
        for name, data in sorted(files.items()):
            entry = tarfile.TarInfo(name)
            entry.mode, entry.mtime, entry.size = 0o644, 0, len(data)
            tar.addfile(entry, io.BytesIO(data))
    record = {"archive": str(destination.relative_to(directory)), **file_info(destination),
              "files": {name: info(data) for name, data in sorted(files.items())}}
    require(bundle_files(directory, record, target) == files, "preserved bundle byte comparison failed")
    return record


def audit(args, report):
    require(re.fullmatch(r"[0-9a-f]{40}", args.revision) is not None, "expected a complete source SHA")
    require(git(args, "rev-parse", args.revision + "^{commit}").decode().strip() == args.revision,
            "source does not resolve to the requested commit")
    objects = {}
    for row in git(args, "ls-tree", "-rz", args.revision).split(b"\0"):
        if row:
            meta, name = row.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            if kind == "blob" and mode in ("100644", "100755"):
                objects[name.decode()] = oid
    source_bytes = {}

    def source(name):
        require(safe(name) and name in objects, "missing or nonregular pinned source: " + name)
        if name not in source_bytes:
            source_bytes[name] = git(args, "cat-file", "blob", objects[name])
        return source_bytes[name]

    for name, digest in HARNESS_HASHES.items():
        require(info(source(name))["sha256"] == digest, "reviewed Occam harness changed: " + name)
    all_files, native, manifest = {}, None, None
    if args.artifact:
        require(all(getattr(args, name) is not None for name in
                    ("artifact_sha256", "artifact_bytes", "run_id", "artifact_id")), "explicit GitHub artifact metadata is required")
        require(re.fullmatch(r"[0-9a-f]{64}", args.artifact_sha256) is not None
                and args.artifact_bytes > 0 and args.run_id > 0 and args.artifact_id > 0, "invalid artifact metadata")
        require(file_info(args.artifact) == {"bytes": args.artifact_bytes, "sha256": args.artifact_sha256}, "outer artifact identity mismatch")
        report["artifact"] = {"id": args.artifact_id, "runId": args.run_id, "jobId": args.job_id, **file_info(args.artifact)}
        with zipfile.ZipFile(args.artifact) as z:
            names = z.namelist()
            require(len(names) == len(set(names)) and all(safe(n) for n in names), "unsafe or duplicate outer ZIP names")
            require(z.testzip() is None, "outer ZIP CRC failure")
            prefix = args.prefix.rstrip("/") + "/"
            require(safe(args.prefix), "unsafe selected prefix")
            selected = [n for n in names if n.startswith(prefix) and not n.endswith("/")]
            require({n[len(prefix):].split("/", 1)[0] for n in selected} == set(TARGETS), "wrong Occam target set")
            for name in selected:
                mode = z.getinfo(name).external_attr >> 16
                require(not stat.S_ISLNK(mode), "symlink in retained ZIP")
                all_files[name[len(prefix):]] = z.read(name)
            native = json.loads(z.read("wasm/check/qualification.json"))["nativeToolchain"]
            manifest = json.loads(z.read("wasm/package/manifest.json"))
            report["outerZip"] = {"entries": len(names), "crcPassed": True, "selectedFiles": len(all_files)}
    else:
        base = args.bundles.resolve()
        index = json.loads((base / "bundles.json").read_text())
        require(index["sourceRevision"] == args.revision and set(index["targets"]) == set(TARGETS), "bundle source/target mismatch")
        for target in TARGETS:
            all_files.update(bundle_files(base, index["targets"][target], target))
        for key in ("nativeInventory", "packageManifest"):
            if key in index:
                record = index[key]
                require(safe(record["path"]), "unsafe archived provenance path")
                data = (base / record["path"]).read_bytes()
                require(info(data) == {k: record[k] for k in ("bytes", "sha256")}, "archived provenance differs")
                if key == "nativeInventory":
                    native = json.loads(data)
                else:
                    manifest = json.loads(data)
        report["artifact"] = {"id": index["artifactId"], "sha256": index["artifactSha256"],
                              "runId": index.get("runId"), "outerZipReopened": False}
        report["inputBundles"] = info((base / "bundles.json").read_bytes())

    native_map = None
    if native is not None:
        require(manifest is not None and manifest["source"]["revision"] == args.revision
                and manifest["source"]["dirty"] is False and manifest["source"]["changedPaths"] == [], "package source mismatch")
        native_map = {row["path"]: row for row in native["files"]}
        require(len(native_map) == len(native["files"]) == native["fileCount"] == manifest["native"]["toolchainFileCount"], "native inventory membership mismatch")
        require(info(canonical(native["files"]))["sha256"] == native["sha256"] == manifest["native"]["toolchainSha256"], "native inventory digest mismatch")
        report["nativeInventory"] = {"records": len(native_map), "sha256": native["sha256"], "packageManifestBound": True}

    receipts = {target: json.loads(all_files[target + "/qualification.json"]) for target in TARGETS}
    required_sources = set(HARNESS_HASHES)
    for target, receipt in receipts.items():
        require(receipt["revision"] == args.revision and receipt["worktree_dirty"] is False
                and receipt["target"] == target, "receipt source/target mismatch: " + target)
        expected = expected_sources(target, objects)
        require(set(receipt["source_sha256"]) == expected, "source inventory membership mismatch: " + target)
        for path, digest in receipt["source_sha256"].items():
            require(info(source(path))["sha256"] == digest, "pinned source hash mismatch: " + path)
        stages = receipt["stage_sha256"]
        require(set(stages) == expected_stages(target), "native stage membership mismatch: " + target)
        if native_map is not None:
            for path, digest in stages.items():
                require(path in native_map and native_map[path]["sha256"] == digest, "staged hash mismatch: " + path)
            if target in ("em22", "em24", "em44"):
                require(receipt["emulator_sha256"] == native_map["lib/ack/em_int"]["sha256"], "full EM interpreter inventory mismatch")
        required_sources |= expected | {row["source"] for row in receipt["results"] if "source" in row}
    for name in required_sources:
        source(name)

    bundle_index = {"schemaVersion": 2, "sourceRevision": args.revision,
                    "artifactId": report["artifact"]["id"], "artifactSha256": report["artifact"]["sha256"],
                    "runId": report["artifact"].get("runId"), "createdAt": report["auditedAt"],
                    "archiveFormat": "xz-compressed POSIX tar; exact regular file bytes, mode 0644 and timestamp 0",
                    "targets": {}}
    for key, value, filename in (("nativeInventory", native, "native-inventory.json"),
                                  ("packageManifest", manifest, "package-manifest.json")):
        if value is not None:
            raw = json.dumps(value, sort_keys=True, indent=2).encode() + b"\n"
            (args.output / filename).write_bytes(raw)
            bundle_index[key] = {"path": filename, **info(raw)}

    with tempfile.TemporaryDirectory(prefix="occam-audit-", dir=args.output) as temporary:
        temporary = Path(temporary)
        pinned, retained = temporary / "source", temporary / "retained"
        for name, data in source_bytes.items():
            path = pinned / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for name, data in all_files.items():
            require(safe(name) and name.split("/", 1)[0] in TARGETS, "unsafe retained path")
            path = retained / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        spec = importlib.util.spec_from_file_location("reviewed_occam_evidence", pinned / "scripts/occam_runtime_evidence.py")
        gate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gate)
        report["targets"] = {}
        for target in TARGETS:
            receipt = receipts[target]
            counts = gate.verify_receipt(retained / target, source_root=pinned)
            require({key: counts[key] for key in ("rows", "executions", "files")} == EXPECTED_COUNTS[target], "reviewed target scope changed")
            require(counts["compile_observations"] == counts["rows"], "compiler observation count differs")
            counts.update(sourceFilesVerified=len(receipt["source_sha256"]),
                          nativeStageRecords=len(receipt["stage_sha256"]),
                          nativeStageRecordsBound=native_map is not None,
                          retainedFiles=sum(n.startswith(target + "/") for n in all_files))
            if args.corruptions:
                env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(temporary))
                command = [sys.executable, str(pinned / "tests/occam/retained-evidence.py"), "--output", str(retained / target)]
                result = subprocess.run(command, env=env, capture_output=True, timeout=180)
                log = {"command": command, "returncode": result.returncode,
                       "stdout_hex": result.stdout.hex(), "stderr_hex": result.stderr.hex()}
                logs = args.output / "logs"
                logs.mkdir(exist_ok=True)
                (logs / (target + ".json")).write_text(json.dumps(log, indent=2) + "\n")
                require(result.returncode == 0 and re.search(rb"Ran 13 tests\b", result.stderr)
                        and result.stderr.rstrip().endswith(b"OK"), "retained-evidence corruption controls failed: " + target)
                counts["corruption_groups"] = 13
            files = {name: data for name, data in all_files.items() if name.startswith(target + "/")}
            bundle_index["targets"][target] = preserve_bundle(args.output, target, files)
            report["targets"][target] = counts
    (args.output / "bundles.json").write_text(json.dumps(bundle_index, sort_keys=True, indent=2) + "\n")
    report["source"] = {"revision": args.revision, "gitTree": git(args, "rev-parse", args.revision + "^{tree}").decode().strip(),
                        "pinnedFilesRehashed": len(source_bytes), "harnessHashes": HARNESS_HASHES,
                        "sourceInventory": {name: info(data) for name, data in sorted(source_bytes.items())}}
    report["bundles"] = info((args.output / "bundles.json").read_bytes())
    report["totals"] = {key: sum(row.get(key, 0) for row in report["targets"].values())
                        for key in ("rows", "compile_observations", "executions", "files", "corruption_groups", "retainedFiles")}
    require(report["totals"]["rows"] == 362 and report["totals"]["executions"] == 250 and report["totals"]["files"] == 16,
            "full reviewed Occam scope differs")
    report["status"] = "passed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--artifact", type=Path)
    inputs.add_argument("--bundles", type=Path, help="directory containing preserved bundles.json and per-target archives")
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--artifact-sha256")
    parser.add_argument("--artifact-bytes", type=int)
    parser.add_argument("--run-id", type=int)
    parser.add_argument("--artifact-id", type=int)
    parser.add_argument("--job-id", type=int)
    parser.add_argument("--prefix", default="wasm/occam-runtime")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--corruptions", action="store_true")
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"schemaVersion": 2, "status": "running",
              "auditedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "expectedSource": args.revision, "verifier": info(Path(__file__).read_bytes()),
              "scope": "Retained CI byte and process-observation replay; no new compiler or target execution",
              "limits": [
                  "Native stage hashes are bound to available package/native inventory records, but absent native executable bytes are not independently rehashed.",
                  "External emulator binary hashes and versions are retained observations; their executable bytes are absent. Full EM interpreter hashes are additionally bound to the native inventory when present.",
                  "Terminal restoration and descriptor flags remain recorded booleans; no new raw device-state trace is reconstructed.",
                  "The selected source inventory and fixture bytes are rehashed from pinned Git blobs; this verifier does not recompute the full repository inventory or establish complete toolchain/bootstrap reproducibility.",
                  "The optional corruption groups replay deliberately modified evidence; they do not represent additional target executions.",
              ]}
    try:
        audit(args, report)
    except Exception as error:
        report["status"], report["error"] = "failed", str(error)
    (args.output / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "error": report.get("error"),
                      "totals": report.get("totals"), "report": str(args.output / "report.json")}, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
