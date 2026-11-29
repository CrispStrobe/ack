#!/usr/bin/env python3
"""Receipt integrity tests using simulated compiler processes, not ACK proofs."""

import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from brickwright_provenance import staged_inventory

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


if __name__ == "__main__":
    unittest.main()
