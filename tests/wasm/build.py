#!/usr/bin/env python3
"""Regression controls for SDK, target inventory and package boundaries."""

import importlib.util
import json
import os
import tempfile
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


class TargetCatalog(unittest.TestCase):
    def setUp(self):
        self.previous_cwd = Path.cwd()
        self.root = Path(__file__).resolve().parents[2]
        os.chdir(self.root)
        self.catalog = self.root / "wasm/targets.json"

    def tearDown(self):
        os.chdir(self.previous_cwd)

    def test_all_maintained_targets_are_accounted_for(self):
        targets, maintained = build.load_targets(self.catalog, ["all"])
        self.assertEqual(len(targets), 23)
        self.assertEqual(set(targets), maintained)
        self.assertEqual(sum(len(value["languages"]) for value in targets.values()), 148)
        self.assertEqual(targets["rpi"]["languages"], ["c", "pascal", "modula2", "basic", "fortran", "occam"])
        for target in ("stc89", "stc15w"):
            self.assertEqual(targets[target]["languages"], ["c", "pascal", "modula2", "basic", "fortran", "occam"])
            self.assertEqual(targets[target]["languageProfiles"]["c"], "integer")

    def test_model_specific_algol_payloads(self):
        targets, _ = build.load_targets(self.catalog, ["all"])
        self.assertEqual(build.algol_models(targets), ["24", "44"])
        for target, expected in (("minix68k", ["24"]), ("em24", ["24"]),
                                 ("linux386", ["44"]), ("cpm", [])):
            with self.subTest(target=target):
                self.assertEqual(build.algol_models({target: targets[target]}), expected)
        invalid = dict(targets["cpm"], languages=["algol68"])
        with self.assertRaisesRegex(ValueError, "not restored"):
            build.algol_models({"cpm": invalid})

    def test_single_target_package(self):
        targets, maintained = build.load_targets(self.catalog, ["cpm"])
        self.assertEqual(list(targets), ["cpm"])
        self.assertEqual(targets["cpm"]["extension"], ".com")
        self.assertEqual(targets["cpm"]["runner"], "cpm")
        self.assertEqual(len(maintained), 23)

    def test_invalid_selection_fails_closed(self):
        for selected in ([], ["missing"], ["../cpm"], ["all", "cpm"], ["cpm", "cpm"]):
            with self.subTest(selected=selected), self.assertRaises(ValueError):
                build.load_targets(self.catalog, selected)

    def test_incomplete_platform_inventory_is_rejected(self):
        catalog = json.loads(self.catalog.read_text())
        del catalog["targets"]["pdpv7"]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "targets.json"
            path.write_text(json.dumps(catalog))
            with self.assertRaisesRegex(ValueError, "every maintained platform"):
                build.load_targets(path, ["all"])

    def test_runner_cannot_be_assigned_to_another_machine(self):
        catalog = json.loads(self.catalog.read_text())
        catalog["targets"]["linux386"]["runner"] = "cpm"
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "targets.json"
            path.write_text(json.dumps(catalog))
            with self.assertRaisesRegex(ValueError, "cannot execute"):
                build.load_targets(path, ["all"])

    def test_native_descriptor_programs(self):
        self.assertEqual(
            build.descriptor_programs(self.root / "plat/msdos86/descr", "msdos86"),
            {"/ack/lib/ack/msdos86/ncg", "/ack/lib/ack/msdos86/as",
             "/ack/lib/ack/em_led", "/ack/bin/aslod"})
        self.assertEqual(
            build.descriptor_programs(self.root / "plat/emvm/descr", "emvm"),
            {"/ack/lib/ack/em_ass"})

    def test_unknown_program_substitution_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "descr"
            for text in ("program {EM}/bin/{NEW_TOOL}\n",
                         "program {EM}/bin/../../outside\n", "name empty\nend\n"):
                path.write_text(text)
                with self.subTest(text=text), self.assertRaises(ValueError):
                    build.descriptor_programs(path, "cpm")

    def test_cleanup_refuses_unrelated_files_before_removing_anything(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            (output / "ack-driver.wasm").write_bytes(b"old")
            (output / "user-source.c").write_text("do not remove")
            with self.assertRaisesRegex(ValueError, "unrelated file"):
                build.clear_generated_package(output)
            self.assertEqual((output / "ack-driver.wasm").read_bytes(), b"old")
            self.assertEqual((output / "user-source.c").read_text(), "do not remove")

    def test_cleanup_removes_obsolete_generated_stages(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            for name in ("manifest.json", "stage-obsolete.wasm", "stage-obsolete.mjs",
                         "ack.mjs", "ACK-Copyright.txt"):
                (output / name).write_bytes(b"old")
            build.clear_generated_package(output)
            self.assertEqual(list(output.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
