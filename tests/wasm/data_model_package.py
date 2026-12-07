#!/usr/bin/env python3
"""Package-boundary controls for declared layouts, without compiler execution.

The fixture packages contain actual source descriptors and projected metadata.
They deliberately contain no compiler executables or target runtime archives;
passing these controls qualifies metadata checks, not a compiled application.
"""

from copy import deepcopy
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
from target_data_model import descriptor_data_model


def load_script(name):
    spec = importlib.util.spec_from_file_location(
        "package_controls_" + name.replace("-", "_"), SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = load_script("build-wasm")
verifier = load_script("verify-wasm-data-models")
generator = load_script("generate-target-data-models")
ALL_TARGETS = sorted(json.loads((ROOT / "wasm/targets.json").read_text())["targets"])


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def fixture_contents(targets=("linux386",)):
    details = {target: {"dataModel": descriptor_data_model(ROOT, target)} for target in targets}
    paths = {"/ack/share/ack/descr/fe": "lib/descr/fe"}
    paths.update({"/ack/share/ack/descr/" + target: "plat/" + target + "/descr" for target in targets})
    inventory, payloads = [], []
    for virtual, source in sorted(paths.items()):
        data = (ROOT / source).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        inventory.append({"path": virtual, "bytes": len(data),
                          "sha256": digest, "nativeSha256": digest})
        payloads.append({"path": virtual, "data": base64.b64encode(data).decode("ascii")})
    manifest = {"schemaVersion": 1, "filesystem": "filesystem.json",
                "capabilities": {"dataModelSchemaVersion": 1, "targets": list(targets),
                                 "targetDetails": details},
                "filesystemInventory": inventory}
    return manifest, {"schemaVersion": 1, "files": payloads}


def save_package(package, manifest, filesystem):
    package.mkdir(parents=True, exist_ok=True)
    write_json(package / "manifest.json", manifest)
    write_json(package / "filesystem.json", filesystem)


def entry_for(entries, target="linux386"):
    virtual = "/ack/share/ack/descr/" + target
    return next(entry for entry in entries if entry["path"] == virtual)


class PackageModels(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.package = Path(self.temporary.name) / "package"
        self.addCleanup(self.temporary.cleanup)

    def reject(self, manifest, filesystem, pattern=None):
        save_package(self.package, manifest, filesystem)
        if pattern:
            with self.assertRaisesRegex(ValueError, pattern):
                verifier.verify_package_models(self.package)
        else:
            with self.assertRaises(ValueError):
                verifier.verify_package_models(self.package)

    def test_all_targets_and_subset_round_trip(self):
        self.assertEqual(len(ALL_TARGETS), 25)
        for targets in (ALL_TARGETS, ["cpm"], ["em24", "linux386", "stc89"]):
            with self.subTest(targets=targets):
                manifest, filesystem = fixture_contents(targets)
                save_package(self.package, manifest, filesystem)
                report = verifier.verify_package_models(self.package)
                self.assertEqual(report["status"], "passed")
                self.assertEqual(report["targets"], targets)
                self.assertEqual(len(report["descriptors"]), len(targets) + 1)
                self.assertEqual(report["manifestSha256"], hashlib.sha256(
                    (self.package / "manifest.json").read_bytes()).hexdigest())
                self.assertEqual(report["filesystemSha256"], hashlib.sha256(
                    (self.package / "filesystem.json").read_bytes()).hexdigest())
                self.assertIn("not compiler execution", report["scope"])
                for virtual, checked in report["descriptors"].items():
                    original = (ROOT / checked["sourcePath"]).read_bytes()
                    self.assertEqual(checked["bytes"], len(original))
                    self.assertEqual(checked["sha256"], hashlib.sha256(original).hexdigest())
                    self.assertIn(virtual, {entry["path"] for entry in filesystem["files"]})
                build.verify_packaged_data_models(ROOT,
                    manifest["capabilities"]["targetDetails"], manifest["filesystemInventory"])

    def test_changed_payload_with_repaired_inventory_still_fails_source_comparison(self):
        for target in ("linux386", "fe"):
            with self.subTest(target=target):
                manifest, filesystem = fixture_contents()
                payload = entry_for(filesystem["files"], target)
                data = base64.b64decode(payload["data"]) + b"\n# substituted package bytes\n"
                payload["data"] = base64.b64encode(data).decode("ascii")
                digest = hashlib.sha256(data).hexdigest()
                entry_for(manifest["filesystemInventory"], target).update(
                    bytes=len(data), sha256=digest, nativeSha256=digest)
                self.reject(manifest, filesystem, "decoded descriptor differs from source")

    def test_repaired_payload_inventory_and_model_hashes_do_not_substitute_source(self):
        manifest, filesystem = fixture_contents()
        payload = entry_for(filesystem["files"])
        data = base64.b64decode(payload["data"]).replace(b"var wa=4", b"var wa=2", 1)
        digest = hashlib.sha256(data).hexdigest()
        payload["data"] = base64.b64encode(data).decode("ascii")
        entry_for(manifest["filesystemInventory"]).update(
            bytes=len(data), sha256=digest, nativeSha256=digest)
        model = manifest["capabilities"]["targetDetails"]["linux386"]["dataModel"]
        model["descriptor"]["sha256"] = digest
        model["c"]["int"]["alignmentBytes"] = 2
        self.reject(manifest, filesystem, "differs from current")

    def test_missing_and_duplicate_inventory_and_payload_members_fail(self):
        for side in ("inventory", "payload"):
            for operation in ("missing", "duplicate"):
                for target in ("linux386", "fe"):
                    with self.subTest(side=side, operation=operation, target=target):
                        manifest, filesystem = fixture_contents()
                        entries = manifest["filesystemInventory"] if side == "inventory" else filesystem["files"]
                        entry = entry_for(entries, target)
                        if operation == "missing":
                            entries.remove(entry)
                        else:
                            entries.append(deepcopy(entry))
                        self.reject(manifest, filesystem,
                                    "missing or duplicate descriptor|duplicate filesystem path")

    def test_inventory_and_payload_alias_paths_are_rejected_before_decode(self):
        canonical = "/ack/share/ack/descr/linux386"
        aliases = (
            "/ack/share/ack/descr/./linux386",
            "/ack/share/ack/descr//linux386",
            "/ack/share/ack/descr/subdirectory/../linux386",
            "/ack/share/ack/descr\\linux386",
            canonical + "\0ignored",
        )
        for side in ("inventory", "payload"):
            for alias in aliases:
                for retain_canonical in (False, True):
                    with self.subTest(side=side, alias=alias, retain_canonical=retain_canonical):
                        manifest, filesystem = fixture_contents()
                        entries = manifest["filesystemInventory"] if side == "inventory" else filesystem["files"]
                        entry = entry_for(entries)
                        if retain_canonical:
                            entry = deepcopy(entry)
                            entries.append(entry)
                        entry["path"] = alias
                        self.reject(manifest, filesystem, "noncanonical filesystem path")

    def test_duplicate_unrelated_inventory_and_payload_members_fail(self):
        # A duplicate not named by dataModel still affects the compiler's
        # filesystem. Canonicalization must cover the entire entry collection.
        for side in ("inventory", "payload"):
            with self.subTest(side=side):
                manifest, filesystem = fixture_contents()
                entries = manifest["filesystemInventory"] if side == "inventory" else filesystem["files"]
                entry = deepcopy(entries[0])
                entry["path"] = "/ack/share/ack/include/alias-control.h"
                entries.extend([entry, deepcopy(entry)])
                self.reject(manifest, filesystem, "duplicate filesystem path")

    def test_boolean_package_and_filesystem_schema_versions_are_rejected(self):
        for side in ("manifest", "filesystem"):
            for version in (True, False, 2, "1"):
                with self.subTest(side=side, version=version):
                    manifest, filesystem = fixture_contents()
                    (manifest if side == "manifest" else filesystem)["schemaVersion"] = version
                    self.reject(manifest, filesystem,
                                "unsupported package " + ("manifest" if side == "manifest" else "filesystem"))

    def test_stale_digest_size_and_invalid_payload_encoding_fail(self):
        for field, value in (("sha256", "0" * 64), ("nativeSha256", "1" * 64),
                             ("bytes", 0), ("bytes", True)):
            with self.subTest(field=field, value=value):
                manifest, filesystem = fixture_contents()
                entry_for(manifest["filesystemInventory"])[field] = value
                self.reject(manifest, filesystem, "inventory or source digest mismatch")
        for data in ("%%%invalid%%%", "YQ", None, 17):
            with self.subTest(encoded=data):
                manifest, filesystem = fixture_contents()
                entry_for(filesystem["files"])["data"] = data
                self.reject(manifest, filesystem)

    def test_profile_version_and_frontend_digest_substitutions_fail(self):
        mutations = (
            lambda m: m.update(profile="ack-cpm-default"),
            lambda m: m.update(schemaVersion=2),
            lambda m: m.update(schemaVersion=True),
            lambda m: m["frontend"].update(sha256="0" * 64),
            lambda m: m["descriptor"].update(path="plat/cpm/descr"),
        )
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                manifest, filesystem = fixture_contents()
                mutate(manifest["capabilities"]["targetDetails"]["linux386"]["dataModel"])
                self.reject(manifest, filesystem)

    def test_qualifier_requires_new_package_extension(self):
        for version in (None, 0, 2, True, "1"):
            with self.subTest(version=version):
                manifest, filesystem = fixture_contents()
                if version is None:
                    del manifest["capabilities"]["dataModelSchemaVersion"]
                else:
                    manifest["capabilities"]["dataModelSchemaVersion"] = version
                self.reject(manifest, filesystem, "must declare data model schema 1")
        manifest, filesystem = fixture_contents(["cpm", "linux386"])
        del manifest["capabilities"]["targetDetails"]["cpm"]["dataModel"]
        self.reject(manifest, filesystem)

    def test_target_membership_is_exact(self):
        mutations = (
            lambda c: c["targets"].append("linux386"),
            lambda c: c["targets"].append("cpm"),
            lambda c: c["targetDetails"].update(cpm={}),
            lambda c: c.update(targets=[]),
        )
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                manifest, filesystem = fixture_contents()
                mutate(manifest["capabilities"])
                self.reject(manifest, filesystem)

    def test_builder_rejects_missing_duplicate_and_stale_descriptor_inventory(self):
        for target in ("linux386", "fe"):
            for change in ("missing", "duplicate", "sha256", "nativeSha256"):
                with self.subTest(target=target, change=change):
                    manifest, _ = fixture_contents()
                    inventory = manifest["filesystemInventory"]
                    entry = entry_for(inventory, target)
                    if change == "missing":
                        inventory.remove(entry)
                    elif change == "duplicate":
                        inventory.append(deepcopy(entry))
                    else:
                        entry[change] = "0" * 64
                    with self.assertRaisesRegex(ValueError, "packaged data model descriptor differs"):
                        build.verify_packaged_data_models(ROOT,
                            manifest["capabilities"]["targetDetails"], inventory)

    def test_builder_rechecks_source_after_metadata_extraction(self):
        for changed in ("lib/descr/fe", "plat/linux386/descr"):
            with self.subTest(changed=changed):
                manifest, _ = fixture_contents()
                source = Path(self.temporary.name) / "source"
                for name in ("lib/descr/fe", "plat/linux386/descr"):
                    path = source / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes((ROOT / name).read_bytes())
                path = source / changed
                path.write_bytes(path.read_bytes() + b"\n# source edited after extraction\n")
                with self.assertRaisesRegex(ValueError, "differs from current"):
                    build.verify_packaged_data_models(source,
                        manifest["capabilities"]["targetDetails"], manifest["filesystemInventory"])

    def test_cli_writes_bound_receipt_then_removes_stale_success_on_rejection(self):
        manifest, filesystem = fixture_contents(["em24", "linux386"])
        save_package(self.package, manifest, filesystem)
        output = Path(self.temporary.name) / "receipts/report.json"
        command = [sys.executable, str(SCRIPTS / "verify-wasm-data-models.py"),
                   "--package", str(self.package), "--output", str(output)]
        passed = subprocess.run(command, capture_output=True, text=True, timeout=20)
        self.assertEqual(passed.returncode, 0, passed.stderr)
        self.assertEqual(json.loads(output.read_text())["targets"], ["em24", "linux386"])
        manifest["capabilities"]["dataModelSchemaVersion"] = 99
        write_json(self.package / "manifest.json", manifest)
        failed = subprocess.run(command, capture_output=True, text=True, timeout=20)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("must declare data model schema 1", failed.stderr)
        self.assertFalse(output.exists(), "a rejected package retained an earlier success receipt")


class GeneratedDocumentation(unittest.TestCase):
    def test_update_document_repairs_only_generated_region_and_is_idempotent(self):
        generated = generator.markdown(generator.catalog_models())
        text = "manual introduction\n" + generator.BEGIN + "\nstale table\n" + generator.END + "\nmanual conclusion\n"
        updated = generator.update_document(text, generated)
        self.assertNotEqual(updated, text)
        self.assertEqual(updated, "manual introduction\n" + generated + "\nmanual conclusion\n")
        self.assertEqual(generator.update_document(updated, generated), updated)
        for broken in ("", text + generator.BEGIN, text.replace(generator.END, "")):
            with self.subTest(text=broken), self.assertRaises(ValueError):
                generator.update_document(broken, generated)

    def test_real_check_detects_drift_without_mutation(self):
        # Run the real CLI against an isolated source fixture. The original
        # checkout and its editable documentation are never modified here.
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            files = ["scripts/generate-target-data-models.py", "scripts/target_data_model.py",
                     "wasm/targets.json", "lib/descr/fe", "doc/TARGET-DATA-MODELS.md"]
            files.extend("plat/" + target + "/" + name
                         for target in ALL_TARGETS for name in ("descr", "build.py"))
            native_only = json.loads((ROOT / "wasm/targets.json").read_text())["nativeOnlyTargets"]
            files.extend(f"plat/{target}/build.py" for target in native_only)
            for name in files:
                destination = source / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, destination)
            document = source / "doc/TARGET-DATA-MODELS.md"
            generated = generator.markdown(generator.catalog_models(source))
            document.write_text(generator.update_document(document.read_text(), generated))
            command = [sys.executable, str(source / "scripts/generate-target-data-models.py"), "--check"]
            original = document.read_bytes()
            passed = subprocess.run(command, capture_output=True, text=True, timeout=20)
            self.assertEqual(passed.returncode, 0, passed.stderr)
            self.assertIn("25 targets match", passed.stdout)
            self.assertEqual(document.read_bytes(), original)
            changed = original.replace(generator.BEGIN.encode(),
                                       (generator.BEGIN + "\nstale generated contents").encode(), 1)
            document.write_bytes(changed)
            failed = subprocess.run(command, capture_output=True, text=True, timeout=20)
            self.assertEqual(failed.returncode, 1, failed.stderr)
            self.assertIn("table is stale", failed.stderr)
            self.assertEqual(document.read_bytes(), changed, "--check must not repair or mutate the document")


if __name__ == "__main__":
    unittest.main()
