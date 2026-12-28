#!/usr/bin/env python3
"""Synthetic offline package checks; no compiler build or network required."""

import hashlib
import importlib.util
import io
import json
import os
import posixpath
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
from urllib.parse import quote, urlsplit
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "verify_native_package", Path(__file__).with_name("verify-native-package.py"))
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)
spec = importlib.util.spec_from_file_location(
    "relocation", Path(__file__).with_name("check-relocated-package.py"))
relocation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(relocation)
spec = importlib.util.spec_from_file_location(
    "staging", Path(__file__).with_name("stage-release-assets.py"))
staging = importlib.util.module_from_spec(spec)
spec.loader.exec_module(staging)
REV = "a" * 40


def published_links(text):
    """Rewrite every source-relative Markdown link to its revision URL."""
    base = "https://github.com/CrispStrobe/ack/blob/" + REV + "/"

    def replace(match):
        url = urlsplit(match[1])
        if url.scheme or url.netloc or not url.path:
            return match[0]
        target = posixpath.normpath(posixpath.join("doc", url.path))
        if target.startswith("../"):
            return match[0]
        published = base + quote(target)
        if url.query:
            published += "?" + url.query
        if url.fragment:
            published += "#" + url.fragment
        return "](" + published + ")"

    return re.sub(r"\]\(([^)\s]+)\)", replace, text)


class WasmSourceTests(unittest.TestCase):
    def setUp(self):
        repo = tempfile.TemporaryDirectory()
        self.addCleanup(repo.cleanup)
        self.root = Path(repo.name)
        self.git("init", "-q")
        self.main = self.commit()
        self.git("update-ref", "refs/remotes/origin/main", self.main)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def commit(self):
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "commit", "--no-gpg-sign", "--allow-empty", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def check_source(self, kind, name, requested="", *, ok=True):
        script = Path(__file__).resolve().with_name("check-wasm-source.sh")
        env = dict(os.environ, GITHUB_REF_TYPE=kind, GITHUB_REF_NAME=name,
                   REQUESTED_REVISION=requested)
        result = subprocess.run(["bash", script], cwd=self.root, env=env,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode == 0, ok, result.stderr)

    def test_versioned_release_and_backfill(self):
        self.check_source("tag", "v0.1.0-rc.1", self.main)
        self.check_source("branch", "main", self.main)
        self.check_source("tag", "v0.1.0-rc.1", self.main[:8], ok=False)
        self.check_source("branch", "main", "main", ok=False)

    def test_rehearsal_requires_exact_commit(self):
        candidate = self.commit()
        self.check_source("branch", "candidate", candidate)
        self.check_source("branch", "candidate", self.main, ok=False)
        self.check_source("tag", "brickwright-wasm-" + candidate, ok=False)

    def test_standalone_wasm(self):
        self.check_source("branch", "main")
        self.check_source("tag", "brickwright-wasm-" + self.main)
        self.check_source("tag", "brickwright-wasm-" + self.main[:8], ok=False)
        self.check_source("tag", "v0.1.0-rc.1", ok=False)


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def package(self, host="linux-x86_64", embedded_changes=None, duplicate=False, version="v0.1.0"):
        self.host = host
        self.manifest = {"schemaVersion": 1, "revision": REV, "sourceTree": "b" * 40,
                         "host": host, "version": version}
        stem = "ack-" + version + "-" + host
        self.path = self.root / (stem + ".manifest.json")
        self.checksum = self.root / (stem + ".sha256")
        self.payload = self.root / (stem + (".tar.gz" if host != "windows-x86_64"
                                             else "-setup.exe"))
        if host != "windows-x86_64":
            record = dict(self.manifest, **(embedded_changes or {}))
            data = json.dumps(record).encode()
            with tarfile.open(self.payload, "w:gz") as archive:
                for _ in range(2 if duplicate else 1):
                    info = tarfile.TarInfo("ack/SOURCE.json")
                    info.size = len(data)
                    archive.addfile(info, io.BytesIO(data))
        else:
            self.payload.write_bytes(b"synthetic installer bytes")
        self.manifest["artifact"] = {"filename": self.payload.name,
                                     "bytes": self.payload.stat().st_size,
                                     "sha256": self.hash(self.payload)}
        self.write_manifest()

    @staticmethod
    def hash(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def write_manifest(self):
        self.path.write_text(json.dumps(self.manifest), encoding="utf-8")
        self.checksum.write_text(
            self.hash(self.payload) + "  " + self.payload.name + "\n" +
            self.hash(self.path) + "  " + self.path.name + "\n", encoding="ascii")

    def verify(self, revision=REV, host=None):
        return verifier.verify(self.path, revision, host or self.host)

    def stage(self, *options, error=None, version="v0.1.0"):
        output = self.root / "files"
        result = subprocess.run([sys.executable, Path(__file__).with_name("stage-release-assets.py"),
                                 "--packages", self.root, "--version", version, "--revision", REV,
                                 "--output", output, *options], capture_output=True, text=True, timeout=20)
        inventory = output / "SHA256SUMS"
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertFalse(inventory.exists())
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = inventory.read_text().splitlines()
        entries = {name: digest for digest, name in (line.split("  ") for line in lines)}
        self.assertEqual(len(entries), len(lines))
        for path in output.iterdir():
            if path != inventory:
                self.assertEqual(entries[path.name], self.hash(path))
        return entries

    def test_staged_release_includes_matrix(self):
        self.package()
        self.package("windows-x86_64")
        matrix = self.root / "report.txt"
        matrix.write_text("16 passed, 0 failed, 2 skipped\n")
        entries = self.stage("--target-matrix", matrix, "--require", "linux-x86_64",
                             "--require", "windows-x86_64", "--optional", "darwin-arm64")
        self.assertEqual(len(entries), 7)
        self.assertEqual(entries["target-matrix.txt"], self.hash(matrix))
        self.assertIn("macOS arm64", (self.root / "missing.md").read_text())

    def test_empty_matrix(self):
        matrix = self.root / "report.txt"
        matrix.touch()
        self.stage("--target-matrix", matrix, error="empty target matrix")

    def test_release_notes_staged_and_checksummed(self):
        built = re.search(r'^#define ACK_VERSION "(.*)"$', (
            staging.ROOT / "util/ack/version.h").read_text(), re.MULTILINE)[1]
        source = staging.ROOT / "doc" / ("RELEASE-NOTES-" + built + ".md")
        draft = source.read_text(encoding="utf-8")
        self.package(version="v" + built)
        matrix = self.root / "report.txt"
        matrix.write_text("qualification summary\n")
        entries = self.stage("--target-matrix", matrix, "--release-notes",
                             "--optional", "darwin-arm64", version="v" + built)
        published = self.root / "files/RELEASE-NOTES.md"
        expected = (published_links(draft.replace(" — draft release notes", "", 1)).rstrip()
                    + "\n\n" + (self.root / "missing.md").read_text())
        self.assertEqual(published.read_text(encoding="utf-8"), expected)
        self.assertEqual(entries["RELEASE-NOTES.md"], self.hash(published))
        self.assertEqual(source.read_text(encoding="utf-8"), draft)
        published.write_text(expected + "changed\n", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "checksum mismatch"):
            staging.check_sums(published.parent / "SHA256SUMS", {"RELEASE-NOTES.md"})

    def test_release_notes_snapshot_version(self):
        matrix = self.root / "report.txt"
        matrix.write_text("qualification summary\n")
        entries = self.stage("--target-matrix", matrix, "--release-notes", version=REV)
        self.assertEqual(set(entries), {"target-matrix.txt", "RELEASE-NOTES.md"})
        self.assertEqual((self.root / "files/RELEASE-NOTES.md").read_text(),
                         staging.release_notes(REV, REV))

    def test_notes_are_not_written_during_backfill(self):
        old = self.root / "existing"
        old.write_text("a" * 64 + "  RELEASE-NOTES.md\n")
        self.assertEqual(self.stage("--existing-sums", old), {"RELEASE-NOTES.md": "a" * 64})
        self.assertFalse((self.root / "files/RELEASE-NOTES.md").exists())

    def test_notes_flag_rejects_backfill(self):
        self.stage("--release-notes", "--existing-sums", self.root / "existing",
                   error="--release-notes requires --target-matrix")

    def test_notes_source_identity(self):
        for version, revision in (("v9.9.9", REV), (REV, "short"), ("other", REV)):
            with self.subTest(version=version, revision=revision):
                with self.assertRaisesRegex(ValueError, "version or revision"):
                    staging.release_notes(version, revision)

    def test_notes_missing_source_and_invalid_links(self):
        header = self.root / "util/ack/version.h"
        header.parent.mkdir(parents=True)
        header.write_text('#define ACK_VERSION "1.2.3"\n')
        note = self.root / "doc/RELEASE-NOTES-1.2.3.md"
        note.parent.mkdir()
        with patch.object(staging, "ROOT", self.root):
            with self.assertRaises(FileNotFoundError):
                staging.release_notes("v1.2.3", REV)
            for body, error in (("", "nonempty draft"),
                                ("[missing](missing.md)", "link is missing"),
                                ("[escape](../../escape.md)", "leaves the source")):
                note.write_text("# ACK 1.2.3 — draft release notes\n\n" + body, encoding="utf-8")
                with self.subTest(body=body), self.assertRaisesRegex(ValueError, error):
                    staging.release_notes("v1.2.3", REV)
            note.write_text("# ACK 1.2.4 — draft release notes\n\nwrong version", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "nonempty draft"):
                staging.release_notes("v1.2.3", REV)
            header.write_text('#define ACK_VERSION "invalid"\n')
            with self.assertRaisesRegex(ValueError, "expected one ACK_VERSION"):
                staging.release_notes("v1.2.3", REV)

    def test_package_and_matrix_workflows_are_opt_in(self):
        def triggers(name):
            workflow = (staging.ROOT / ".github/workflows" / name).read_text()
            return workflow.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]

        matrix = triggers("target-matrix.yml")
        self.assertNotIn("  push:", matrix)
        self.assertIn("  pull_request:", matrix)
        self.assertIn("  workflow_call:", matrix)

        standalone = triggers("brickwright-wasm-release.yml")
        self.assertNotIn("    branches:", standalone)
        self.assertIn("    tags: ['brickwright-wasm-*']", standalone)
        self.assertIn("      qualification_revision:", standalone)

        release = triggers("release.yml")
        self.assertIn("    branches: ['ci/release-rehearsal-*']", release)
        self.assertIn("    tags: ['v*']", release)
        for config in (matrix, standalone, release):
            self.assertIn("  workflow_dispatch:", config)

    def test_release_workflow_publishes_verified_notes(self):
        workflow = (staging.ROOT / ".github/workflows/release.yml").read_text()
        self.assertIn("--target-matrix .obj/receipts/target-matrix.txt --release-notes", workflow)
        publish = workflow.split("\n  publish:\n")[1].split("\n  upload:\n")[0]
        self.assertIn("body_path: .obj/assets/files/RELEASE-NOTES.md", publish)
        self.assertIn("generate_release_notes: false", publish)
        self.assertIn("grep -Eq '^[0-9a-f]{64}  RELEASE-NOTES.md$' SHA256SUMS", publish)
        self.assertNotIn("--release-notes", workflow.split("\n  upload:\n")[1])

    def test_publish_recheck_rejects_missing_or_changed_notes(self):
        workflow = (staging.ROOT / ".github/workflows/release.yml").read_text()
        publish = workflow.split("\n  publish:\n")[1].split("\n  upload:\n")[0]
        commands = publish.split("      - name: Recheck the downloaded assets\n")[1]
        commands = commands.split("        run: |\n", 1)[1].split("      - name:", 1)[0]
        commands = textwrap.dedent(commands)
        files = self.root / ".obj/assets/files"
        files.mkdir(parents=True)
        notes = files / "RELEASE-NOTES.md"
        notes.write_text("Tested release notes\n")
        sums = files / "SHA256SUMS"
        sums.write_text(self.hash(notes) + "  RELEASE-NOTES.md\n")

        def recheck(ok):
            result = subprocess.run(["bash", "-e", "-c", commands], cwd=self.root,
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode == 0, ok, result.stderr)

        recheck(True)
        notes.write_text("Changed release notes\n")
        recheck(False)
        # A nonempty body still needs its own checksum inventory entry.
        payload = files / "archive.tar.gz"
        payload.write_bytes(b"fixture")
        sums.write_text(self.hash(payload) + "  archive.tar.gz\n")
        recheck(False)
        notes.unlink()
        recheck(False)

    def test_staging_requires_native_inventory(self):
        self.package()
        self.checksum.write_text(self.checksum.read_text().splitlines()[0] + "\n")
        self.stage("--target-matrix", self.checksum, error="checksum inventory mismatch")

    def test_staging_requires_wasm_inventory(self):
        wasm = self.root / "wasm"
        wasm.mkdir()
        (wasm / "SHA256SUMS").write_text("a" * 64 + "  manifest.json\n")
        self.stage("--wasm", wasm, "--target-matrix", wasm / "SHA256SUMS",
                   error="omits ack-wasm.zip")

    def test_backfill_keeps_old_entries(self):
        self.package("darwin-arm64")
        old = self.root / "existing"
        old.write_text("a" * 64 + "  target-matrix.txt\n" + "b" * 64 + "  old.tar.gz\n" +
                       "c" * 64 + "  " + self.payload.name + "\n")
        entries = self.stage("--existing-sums", old)
        self.assertEqual(len(entries), 5)
        self.assertEqual(entries["target-matrix.txt"], "a" * 64)
        self.assertEqual(entries["old.tar.gz"], "b" * 64)
        self.assertEqual(entries[self.payload.name], self.hash(self.payload))

    def test_backfill_requires_readable_unique_inventory(self):
        old = self.root / "existing"
        self.stage("--existing-sums", old, error="existing")
        for text, reason in [("", "empty checksum"), ("truncated", "invalid"),
                             (("a" * 64 + "  asset.zip\n") * 2, "duplicate")]:
            with self.subTest(text=text):
                old.write_text(text)
                self.stage("--existing-sums", old, error=reason)

    def test_stale_staging_directory(self):
        stale = self.root / "files" / "old.zip"
        stale.parent.mkdir()
        stale.write_bytes(b"old")
        self.stage("--target-matrix", stale, error="must be empty")

    def test_linux(self):
        self.package()
        self.assertEqual(self.verify()["sha256"], self.hash(self.payload))

    def test_macos_archives(self):
        for arch, other in (("arm64", "x86_64"), ("x86_64", "arm64")):
            with self.subTest(arch=arch):
                self.package("darwin-" + arch)
                self.assertEqual(self.verify()["sha256"], self.hash(self.payload))
                with self.assertRaisesRegex(ValueError, "host mismatch"):
                    self.verify(host="darwin-" + other)
                self.package("darwin-" + arch, embedded_changes={"host": "darwin-" + other})
                with self.assertRaisesRegex(ValueError, "embedded source record mismatch"):
                    self.verify()

    def test_native_host_required(self):
        with patch.object(relocation.platform, "system", return_value="Darwin"), \
                patch.object(relocation.platform, "machine", return_value="arm64"):
            relocation.check_host("darwin-arm64")
            for label in ("linux-x86_64", "darwin-x86_64", "darwin-unknown"):
                with self.assertRaisesRegex(RuntimeError, "native"):
                    relocation.check_host(label)

    def test_extracted_driver(self):
        driver = self.root / "bin/ack"
        driver.parent.mkdir()
        driver.write_bytes(b"placeholder")
        header = self.root / "util/ack/version.h"
        header.parent.mkdir(parents=True)
        header.write_text('#define ACK_VERSION "1.2.3"\n', encoding="ascii")
        ok = dict(returncode=0, stdout="ack (Amsterdam Compiler Kit, CrispStrobe fork) 1.2.3\n",
                  stderr="")
        manifest = dict(version=REV, host="darwin-arm64")

        def probe():
            return relocation.check_driver(self.root, self.root, {}, self.root, manifest)

        with patch.object(relocation, "ROOT", self.root), patch.object(relocation, "run") as run:
            run.return_value = ok
            self.assertEqual(probe()["sha256"], self.hash(driver))
            self.assertEqual(run.call_args_list[0].args[0], ["lipo", driver, "-verify_arch", "arm64"])
            self.assertEqual(run.call_args.args[0], [driver, "--version"])
            run.return_value = dict(ok, returncode=1)
            with self.assertRaisesRegex(RuntimeError, "architecture"):
                probe()
            manifest.update(version="v1.2.3", host="linux-x86_64")
            run.return_value = ok
            self.assertEqual(probe()["version"], "1.2.3")
            for change in (dict(returncode=1), dict(returncode=None), dict(stderr="warning"),
                           dict(stdout=ok["stdout"].replace("1.2.3", "1.2.4"))):
                run.return_value = dict(ok, **change)
                with self.assertRaisesRegex(RuntimeError, "extracted ack"):
                    probe()
            manifest["version"] = "v1.2.4"
            with self.assertRaisesRegex(RuntimeError, "release tag"):
                probe()

    def test_windows(self):
        self.package("windows-x86_64")
        self.assertEqual(self.verify()["host"], "windows-x86_64")

    def test_wrong_expected_source_and_host(self):
        self.package()
        with self.assertRaisesRegex(ValueError, "revision mismatch"):
            self.verify("c" * 40)
        with self.assertRaisesRegex(ValueError, "host mismatch"):
            self.verify(host="windows-x86_64")

    def test_modified_bytes(self):
        self.package("windows-x86_64")
        self.payload.write_bytes(b"x" * self.payload.stat().st_size)
        with self.assertRaisesRegex(ValueError, "artifact bytes mismatch"):
            self.verify()

    def test_modified_manifest(self):
        self.package()
        self.path.write_bytes(self.path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "checksum inventory mismatch"):
            self.verify()

    def test_duplicate_checksum(self):
        self.package()
        self.checksum.write_bytes(self.checksum.read_bytes() * 2)
        with self.assertRaisesRegex(ValueError, "duplicate checksum"):
            self.verify()

    def test_missing_checksum(self):
        self.package()
        self.checksum.unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify()

    def test_malformed_checksum(self):
        self.package()
        self.checksum.write_text("not a checksum\n", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "malformed checksum entry"):
            self.verify()

    def test_missing_artifact(self):
        self.package()
        self.payload.unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify()

    def test_unknown_host(self):
        self.package()
        with self.assertRaisesRegex(ValueError, "unsupported native package host"):
            self.verify(host="linux-aarch64")

    def test_path_escape(self):
        self.package()
        self.manifest["artifact"]["filename"] = "../" + self.payload.name
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "artifact filename mismatch"):
            self.verify()

    def test_embedded_identity(self):
        self.package(embedded_changes={"sourceTree": "c" * 40})
        with self.assertRaisesRegex(ValueError, "embedded source record mismatch"):
            self.verify()

    def test_duplicate_embedded_identity(self):
        self.package(duplicate=True)
        with self.assertRaisesRegex(ValueError, "invalid embedded source record"):
            self.verify()

    def test_unsupported_schema(self):
        self.package()
        self.manifest["schemaVersion"] = True
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "unsupported manifest schema"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
