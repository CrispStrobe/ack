#!/usr/bin/env python3
"""Provenance/negative controls with simulated drivers, not BASIC execution proof."""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

from brickwright_provenance import sha256, staged_inventory


SPEC = importlib.util.spec_from_file_location("basic_for", Path(__file__).with_name("brickwright-basic-for.py"))
SUITE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SUITE)


class Receipts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.ack = self.root / "staging" / "bin" / "ack"
        self.ack.parent.mkdir(parents=True)
        self.receipt = self.root / "staging" / "share" / "ack" / "brickwright-build.json"
        self.receipt.parent.mkdir(parents=True)
        self.smoke = self.root / "smoke.json"
        self.output = self.root / "output"
        self.driver("Path(sys.argv[sys.argv.index('-o') + 1]).write_bytes(b'fresh')\n")

    def driver(self, code):
        self.ack.write_text("#!/usr/bin/env python3\nimport sys\nfrom pathlib import Path\n" + code)
        self.ack.chmod(0o755)
        inventory = staged_inventory(self.ack.parent.parent)
        compiler = {"repository": "https://github.com/CrispStrobe/ack", "revision": "a" * 40,
                    "dirty": False, "changedPaths": [], "sourceTreeSha256": "b" * 64,
                    "ackSha256": sha256(self.ack), "provenance": "recorded",
                    "toolchainVerified": True, "toolchainSha256": inventory["sha256"],
                    "toolchainFileCount": inventory["fileCount"]}
        self.smoke.write_text(json.dumps({"stage": "compile", "compiler": compiler}))
        self.receipt.write_text(json.dumps(dict(compiler, toolchain=inventory)))

    def compile(self):
        with contextlib.redirect_stdout(io.StringIO()):
            success = SUITE.compile_suite(self.ack, self.smoke, self.output, 5)
        return success, json.loads((self.output / "manifest.json").read_text())

    def test_suite_records_controls_without_execution_or_capability_claims(self):
        success, manifest = self.compile()
        self.assertTrue(success)
        self.assertEqual(len(manifest["cells"]), 12)
        self.assertEqual({cell["purpose"] for cell in manifest["cells"]},
                         {"regression", "known-limitation", "unsupported-control"})
        for cell in manifest["cells"]:
            self.assertEqual(cell["artifact"]["sha256"], sha256(self.output / cell["artifact"]["path"]))
            self.assertEqual(cell["run"], {"status": "not-run"})
            self.assertEqual("-O" in cell["compile"]["command"], cell["optimization"] == "optimized")
            if cell["purpose"] == "unsupported-control":
                self.assertEqual((cell["platform"], cell["case"], cell["expectedOutput"]),
                                 ("cpm", "floating-for", "TRAP!"))

    def test_changed_runtime_rejects_provenance_and_removes_stale_manifest(self):
        self.compile()
        (self.receipt.parent / "runtime.a").write_bytes(b"unrecorded runtime")
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.compile()
        self.assertFalse((self.output / "manifest.json").exists())

    def test_mismatched_compiler_source_identity_is_rejected(self):
        manifest = json.loads(self.smoke.read_text())
        manifest["compiler"]["revision"] = "c" * 40
        self.smoke.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.compile()

    def test_mismatched_source_exclusions_are_rejected(self):
        manifest = json.loads(self.smoke.read_text())
        manifest["compiler"]["sourceExcludedPaths"] = ["lang"]
        self.smoke.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.compile()

    def test_runtime_changed_during_suite_cannot_publish_a_receipt(self):
        self.driver("Path(sys.argv[sys.argv.index('-o') + 1]).write_bytes(b'fresh')\n"
                    "Path(__file__).with_name('runtime.a').write_bytes(b'changed')\n")
        with self.assertRaisesRegex(ValueError, "changed during compilation"):
            self.compile()
        self.assertFalse((self.output / "manifest.json").exists())

    def test_compile_failure_cannot_reuse_previous_binaries(self):
        self.compile()
        self.driver("sys.exit(7)\n")
        success, manifest = self.compile()
        self.assertFalse(success)
        self.assertFalse(list(self.output.rglob("*.com")))
        self.assertTrue(all(cell["artifact"] is None for cell in manifest["cells"]))
        self.assertTrue(all(cell["compile"]["returnCode"] == 7 for cell in manifest["cells"]))

    def test_empty_success_is_rejected(self):
        self.driver("Path(sys.argv[sys.argv.index('-o') + 1]).touch()\n")
        success, manifest = self.compile()
        self.assertFalse(success)
        self.assertTrue(all(cell["artifact"] is None for cell in manifest["cells"]))


if __name__ == "__main__":
    unittest.main()
