#!/usr/bin/env python3
"""Receipt integrity tests using simulated compiler processes, not ACK proofs."""

import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest

from brickwright_provenance import BUILD_PRODUCTS, source_metadata, staged_inventory

sys.dont_write_bytecode = True
SPEC = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("brickwright-smoke.py"))
SMOKE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SMOKE)


class Receipts(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.ack = self.root / "staging" / "bin" / "ack"
        self.ack.parent.mkdir(parents=True)
        self.output = self.root / "output"

    def driver(self, code):
        self.ack.write_text("#!/usr/bin/env python3\nimport sys\nfrom pathlib import Path\n" + code)
        self.ack.chmod(0o755)

    def compile(self):
        with contextlib.redirect_stdout(io.StringIO()):
            success = SMOKE.compile_matrix(self.ack, self.output, 5)
        return success, json.loads((self.output / "manifest.json").read_text())

    def test_matrix_records_bytes_and_distinct_abis_without_execution_claims(self):
        self.driver("Path(sys.argv[sys.argv.index('-o')+1]).write_bytes(b'fresh')\n")
        success, receipt = self.compile()
        self.assertTrue(success)
        self.assertEqual(len(receipt["cells"]), 8)
        self.assertEqual(receipt["compiler"]["provenance"], "unrecorded")
        self.assertIsNone(receipt["compiler"]["revision"])
        for cell in receipt["cells"]:
            self.assertEqual(cell["abi"], {"msdos86": "dos", "cpm": "cpm"}[cell["platform"]])
            self.assertEqual(cell["artifact"]["sha256"], hashlib.sha256(b"fresh").hexdigest())
            self.assertEqual(cell["run"]["status"], "not-run")
            self.assertEqual("-ansi" in cell["compile"]["command"], cell["language"] == "c")

    def test_failed_cell_cannot_reuse_stale_artifact(self):
        stale = self.output / "cpm" / "basic.com"
        stale.parent.mkdir(parents=True)
        stale.write_bytes(b"old successful binary")
        self.driver("if '-mcpm' in sys.argv and sys.argv[-1].endswith('.bas'): sys.exit(7)\n"
                    "Path(sys.argv[sys.argv.index('-o')+1]).write_bytes(b'fresh')\n")
        success, receipt = self.compile()
        self.assertFalse(success)
        self.assertFalse(stale.exists())
        failed = [cell for cell in receipt["cells"] if cell["compile"]["status"] == "failed"]
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["compile"]["returnCode"], 7)
        self.assertIsNone(failed[0]["artifact"])

    def test_empty_success_is_a_failed_compile(self):
        self.driver("Path(sys.argv[sys.argv.index('-o')+1]).touch()\n")
        success, receipt = self.compile()
        self.assertFalse(success)
        self.assertTrue(all(cell["artifact"] is None for cell in receipt["cells"]))

    def test_compiler_changed_during_suite_cannot_publish_a_receipt(self):
        self.driver("Path(sys.argv[sys.argv.index('-o')+1]).write_bytes(b'fresh')\n"
                    "with open(__file__, 'a') as driver: driver.write('\\n')\n")
        self.output.mkdir()
        (self.output / "manifest.json").write_text("stale receipt")
        with self.assertRaisesRegex(ValueError, "compiler changed during compilation"):
            self.compile()
        self.assertFalse((self.output / "manifest.json").exists())

    def test_mismatched_build_provenance_is_rejected(self):
        self.driver("sys.exit(0)\n")
        provenance = self.root / "staging" / "share" / "ack" / "brickwright-build.json"
        provenance.parent.mkdir(parents=True)
        provenance.write_text(json.dumps({"ackSha256": "0" * 64}))
        with self.assertRaisesRegex(ValueError, "hash does not match"):
            self.compile()

    def test_changed_runtime_is_rejected_even_when_driver_is_unchanged(self):
        self.driver("sys.exit(0)\n")
        staging = self.ack.parent.parent
        library = staging / "share" / "ack" / "cpm" / "libbasic.a"
        library.parent.mkdir(parents=True)
        library.write_bytes(b"recorded runtime")
        provenance = staging / "share" / "ack" / "brickwright-build.json"
        provenance.write_text(json.dumps({"ackSha256": SMOKE.digest(self.ack),
                                         "toolchain": staged_inventory(staging)}))
        library.write_bytes(b"different runtime")
        with self.assertRaisesRegex(ValueError, "staged toolchain does not match"):
            self.compile()

    def test_build_products_do_not_change_identity_without_gitignore(self):
        checkout = self.root / "old-compiler"
        checkout.mkdir()
        subprocess.run(["git", "init", "--quiet", str(checkout)], check=True)
        subprocess.run(["git", "-C", str(checkout), "remote", "add", "origin",
                        "https://github.com/CrispStrobe/ack.git"], check=True)
        source = checkout / "source.c"
        source.write_text("int value = 1;\n")
        subprocess.run(["git", "-C", str(checkout), "add", "source.c"], check=True)
        subprocess.run(["git", "-C", str(checkout), "-c", "user.name=Receipt Test",
                        "-c", "user.email=receipt-test@example.invalid", "commit", "--quiet",
                        "-m", "source fixture"], check=True)
        before = source_metadata(checkout, excluded_paths=BUILD_PRODUCTS)
        (checkout / ".obj").mkdir()
        (checkout / ".obj" / "compiler.o").write_bytes(b"generated object")
        (checkout / ".ninja_log").write_text("generated log\n")
        (checkout / "compile_commands.json").write_text("[]\n")
        after = source_metadata(checkout, excluded_paths=BUILD_PRODUCTS)
        self.assertEqual(before["sha256"], after["sha256"])
        self.assertFalse(after["dirty"])
        self.assertEqual(after["excludedPaths"], list(BUILD_PRODUCTS))
        # Excluding products must not weaken detection of real untracked inputs
        # or edits to existing source files.
        (checkout / "extra.c").write_text("int extra = 2;\n")
        untracked = source_metadata(checkout, excluded_paths=BUILD_PRODUCTS)
        self.assertNotEqual(before["sha256"], untracked["sha256"])
        self.assertTrue(untracked["dirty"])
        source.write_text("int value = 3;\n")
        changed = source_metadata(checkout, excluded_paths=BUILD_PRODUCTS)
        self.assertNotEqual(untracked["sha256"], changed["sha256"])


if __name__ == "__main__":
    unittest.main()
