"""Exercise the real Make regeneration logic with a tiny stand-in generator."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Inputs(unittest.TestCase):
    def test_regeneration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build").mkdir()
            for name in ("ab.mk", "fingerprint.py"):
                shutil.copy(ROOT / "build" / name, root / "build")
            (root / "Makefile").write_text("include build/ab.mk\nprobe:\n\t@echo ready\n")
            source = root / "build.py"
            source.write_text("before")
            (root / "build/ab.py").write_text(
                "from pathlib import Path\n"
                "for name in ['build.ninja', 'build.targets', 'compile_commands.json']:\n"
                "    Path('.obj', name).write_text('ninja-targets = +tiny' if name == 'build.targets' else '')\n")

            env = os.environ.copy()
            for key in ("MAKEFLAGS", "MAKEOVERRIDES", "MFLAGS", "OBJ"):
                env.pop(key, None)

            def generated(marker, platform="em22"):
                env["ACK_TEST_SECRET"] = marker
                run = subprocess.run([shutil.which("gmake") or "make", "probe", "PLATS=" + platform],
                                     cwd=root, env=env, text=True, capture_output=True, timeout=30)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertNotIn("ACK_TEST_SECRET", (root / ".obj/vars.txt").read_text())
                return "AB" in run.stdout.splitlines()

            self.assertTrue(generated("one"))
            self.assertFalse(generated("two"))
            stamp = source.stat().st_mtime_ns
            source.write_text("after!")
            os.utime(source, ns=(stamp, stamp))
            self.assertTrue(generated("two"))
            self.assertTrue(generated("two", "em44"))
            # A recursive recipe prefixed with + runs even under make -n.
            for flags in (["-n"], []):
                run = subprocess.run([shutil.which("gmake") or "make", *flags, "+tiny",
                                      "NINJA=touch ninja-ran && true", "PLATS=em44"],
                                     cwd=root, env=env, text=True, capture_output=True, timeout=30)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual((root / "ninja-ran").exists(), not flags)


if __name__ == "__main__":
    unittest.main()
