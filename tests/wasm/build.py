#!/usr/bin/env python3
"""Regression controls for the Wasm build's pinned SDK version check."""

import importlib.util
from pathlib import Path
import sys
import unittest


scripts = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(scripts))
spec = importlib.util.spec_from_file_location("build_wasm", scripts / "build-wasm.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

BANNER = ("emcc (Emscripten gcc/clang-like replacement + linker emulating GNU ld) "
          "4.0.23-git (7a5d93b50f6a3a35e85a0d2fc9e667b8498e6aed)")
SANITY = "shared:INFO: (Emscripten: Running sanity checks)"


class ToolchainVersion(unittest.TestCase):
    def test_initialized_sdk(self):
        self.assertEqual(build.emscripten_version(BANNER + "\nCopyright (C) 2026\n"), BANNER)

    def test_first_sdk_invocation(self):
        self.assertEqual(build.emscripten_version(SANITY + "\n" + BANNER + "\n"), BANNER)

    def test_diagnostics_after_banner(self):
        self.assertEqual(build.emscripten_version(BANNER + "\n" + SANITY + "\n"), BANNER)

    def test_release_banner(self):
        banner = BANNER.replace("4.0.23-git", "4.0.23")
        self.assertEqual(build.emscripten_version(banner), banner)

    def test_wrong_version(self):
        with self.assertRaisesRegex(ValueError, "expected Emscripten 4.0.23"):
            build.emscripten_version(SANITY + "\n" + BANNER.replace("4.0.23", "4.0.22"))

    def test_version_prefix_is_not_a_match(self):
        with self.assertRaisesRegex(ValueError, "expected Emscripten 4.0.23"):
            build.emscripten_version(BANNER.replace("4.0.23", "4.0.230"))

    def test_wrong_compiler_source(self):
        with self.assertRaisesRegex(ValueError, "pinned emsdk compiler source revision"):
            build.emscripten_version(BANNER.replace("7a5d93b50f6a3a35e85a0d2fc9e667b8498e6aed", "0" * 40))

    def test_missing_banner(self):
        for output in ("", SANITY, "warning: " + BANNER):
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, "found 0"):
                build.emscripten_version(output)

    def test_multiple_banners(self):
        with self.assertRaisesRegex(ValueError, "found 2"):
            build.emscripten_version(BANNER + "\n" + BANNER)


if __name__ == "__main__":
    unittest.main()
