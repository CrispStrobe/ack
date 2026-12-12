#!/usr/bin/env python3
"""Synthetic offline package checks; no compiler build or network required."""

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "verify_native_package", Path(__file__).with_name("verify-native-package.py"))
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)
spec = importlib.util.spec_from_file_location(
    "relocation", Path(__file__).with_name("check-relocated-package.py"))
relocation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(relocation)
REV = "a" * 40


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def package(self, host="linux-x86_64", embedded_changes=None, duplicate=False):
        self.host = host
        self.manifest = {"schemaVersion": 1, "revision": REV, "sourceTree": "b" * 40,
                         "host": host, "version": "v0.1.0"}
        stem = "ack-v0.1.0-" + host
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
            self.assertEqual(run.call_args_list[0].args[0], ["lipo", "-verify_arch", "arm64", driver])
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
