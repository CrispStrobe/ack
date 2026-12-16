#!/usr/bin/env python3
"""Regression controls for SDK, target inventory and package boundaries."""

import importlib.util
import contextlib
import io
import json
import os
import shlex
import tempfile
from pathlib import Path
import sys
import unittest
from unittest import mock
import zipfile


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


class CompilerRecipeReplay(unittest.TestCase):
    def test_native_cache_launcher_is_removed_from_wasm_compile_and_link(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            native = work / "native"
            native.mkdir()
            objects = work / "objects"
            emcc = work / "emcc"
            emcc.with_name("emar").touch()
            stage = native / "driver"
            archive = native / "libdriver.a"
            obj = native / "driver.o"
            stages = {"ack-driver": ("/ack/bin/ack", "driver")}
            steps = [
                (obj, ["clang", "-c", "-o", str(obj), "driver.c", "-DVALUE=42"]),
                (archive, ["ar", "cqs", str(archive), str(obj)]),
                (stage, ["clang", "-o", str(stage), str(archive), "-Wl,--gc-sections"]),
            ]
            with mock.patch.multiple(build, NATIVE=native, OBJECTS=objects), \
                    mock.patch.object(build, "run"), contextlib.redirect_stdout(io.StringIO()):
                baseline = None
                for launcher in ([], ["ccache"], ["/tools/sccache"]):
                    with self.subTest(launcher=launcher):
                        rules = []
                        for index, (output, args) in enumerate(steps):
                            script = native / f"rule-{index}.sh"
                            command = launcher + args if args[0] == "clang" else args
                            script.write_text("( " + shlex.join(command) + " )\n")
                            rules.append(f"build {output} :rule\n command= sh {script}\n")
                        (native / "build.ninja").write_text("".join(rules))
                        recipes = build.dependency_closure(build.read_recipes(), stages)
                        commands = build.rebuild_stages(recipes, stages, str(emcc), work, 1)
                        if not launcher:
                            baseline = commands
                            compile, pack, link = commands
                            self.assertIn("-DVALUE=42", compile)
                            self.assertEqual(pack[3:], [str(objects / "driver.o")])
                            self.assertIn(str(objects / "libdriver.a"), link)
                            self.assertIn("-Wl,--gc-sections", link)
                        else:
                            self.assertEqual(commands, baseline)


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
        self.assertEqual(len(targets), 26)
        native_only = json.loads(self.catalog.read_text())["nativeOnlyTargets"]
        self.assertEqual(set(targets) | set(native_only), maintained)
        self.assertFalse(set(targets) & set(native_only))
        self.assertEqual(sum(len(value["languages"]) for value in targets.values()), 156)
        eater = targets["eater65c02"]
        self.assertEqual(eater["languages"], ["c", "pascal"])
        self.assertEqual((eater["extension"], eater["maxArtifactBytes"]), (".rom", 32768))
        self.assertEqual(targets["linux68000"]["languages"], ["c", "pascal", "modula2"])
        self.assertEqual(targets["z80native"]["languages"], ["c", "pascal", "modula2"])
        self.assertEqual(targets["z80native"]["maxArtifactBytes"], 32768)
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

    def test_external_em_does_not_advertise_the_pascal_console(self):
        general, _ = build.select_targets(self.root, ["em44"], external_only=False)
        external, _ = build.select_targets(self.root, None, external_only=True)
        self.assertEqual(general["em44"]["pascalConsoleProfile"], "classical-console-v1")
        self.assertEqual(external["em44"]["languages"], ["em"])
        self.assertNotIn("pascalConsoleProfile", external["em44"])

    def test_single_target_package(self):
        targets, maintained = build.load_targets(self.catalog, ["cpm"])
        self.assertEqual(list(targets), ["cpm"])
        self.assertEqual(targets["cpm"]["extension"], ".com")
        self.assertEqual(targets["cpm"]["runner"], "cpm")
        self.assertEqual(maintained, {path.parent.name for path in self.root.glob("plat/*/build.py")})

    def test_invalid_selection_fails_closed(self):
        for selected in ([], ["missing"], ["rp2040"], ["osxarm64"],
                         ["../cpm"], ["all", "cpm"], ["cpm", "cpm"]):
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
        targets, _ = build.load_targets(self.catalog, ["all"])
        self.assertEqual({name for name, target in targets.items() if target["runner"] == "em"},
                         {"em22", "em44"})
        for target, runner in [("linux386", "cpm"), ("em24", "em"), ("emvm", "em")]:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as temporary:
                catalog = json.loads(self.catalog.read_text())
                catalog["targets"][target]["runner"] = runner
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


class NativeBuildCommand(unittest.TestCase):
    def setUp(self):
        self.previous_cwd = Path.cwd()
        self.root = Path(__file__).resolve().parents[2]
        os.chdir(self.root)
        self.addCleanup(os.chdir, self.previous_cwd)
        self.catalog, _ = build.load_targets(self.root / "wasm/targets.json", ["all"])

    def command_for(self, selected):
        targets = {name: self.catalog[name] for name in selected}
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            native = source / "native"
            with mock.patch.object(build, "NATIVE", native), \
                    mock.patch.object(build.shutil, "which", side_effect=lambda name: "/tools/" + name), \
                    mock.patch.object(build, "run") as run:
                command = build.native_build(source, 2, targets)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], command)
            self.assertIn("+compiler", command)
            self.assertIn("plat/cpm/emu/+emu", command)
            return command

    def test_native_targets_do_not_require_the_unavailable_compact_em_runner(self):
        # em24/em44 and Algol's bootstrap use util/int. Their selected build
        # graphs, like CP/M and MIPS, do not load util/emvm via platform tests.
        for selected in (("cpm",), ("linuxmips",), ("em24",), ("em44",),
                         ("cpm", "linuxmips", "em24", "em44")):
            with self.subTest(selected=selected):
                self.assertNotIn("util/emvm/+emvm", self.command_for(selected))

    def test_compact_em_selections_keep_their_native_execution_runner(self):
        for selected in (("em22",), ("emvm",), ("linuxmips", "em22"), tuple(self.catalog)):
            with self.subTest(selected=selected):
                self.assertEqual(self.command_for(selected).count("util/emvm/+emvm"), 1)

    def test_full_em_and_occam_dependencies_remain_separate(self):
        for target in ("linuxmips", "em22", "em24", "em44", "emvm"):
            with self.subTest(target=target):
                command = self.command_for((target,))
                self.assertIn("+em-interpreter", command)
                self.assertEqual("util/emvm/+emvm_host" in command, target == "emvm")
                self.assertEqual("lang/a68s/+all_" + target in command,
                                 "algol68" in self.catalog[target]["languages"])
        self.assertNotIn("+em-interpreter", self.command_for(("cpm",)))


class CompatibilityPackage(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.output = self.root / "package"
        self.output.mkdir()
        for name, relative in build.WEB_ASSETS.items():
            path = self.source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("source asset: " + name + "\n")
        self.adapter = self.source / "wasm/i51/ack-i51.mjs"
        self.adapter.write_text("import { createCompiler } from '../ack.mjs';\n")

    def test_adapter_is_flattened_without_overwriting_canonical_worker_or_editor(self):
        assets = build.read_web_assets(self.source)
        self.assertEqual(assets["ack-i51.mjs"], b"import { createCompiler } from './ack.mjs';\n")
        self.assertEqual(assets["worker.mjs"], b"source asset: worker.mjs\n")
        self.assertEqual(assets["i51-worker.mjs"], b"source asset: i51-worker.mjs\n")
        self.assertEqual(assets["index.html"], b"source asset: index.html\n")
        self.assertEqual(assets["i51.html"], b"source asset: i51.html\n")
        self.assertEqual(assets["i51-blink.c"], b"source asset: i51-blink.c\n")
        self.assertEqual(self.adapter.read_text(), "import { createCompiler } from '../ack.mjs';\n")

    def test_adapter_import_change_requires_review(self):
        for source in ("export const oldPipeline = true;\n",
                       "import a from '../ack.mjs';\nimport b from '../ack.mjs';\n"):
            self.adapter.write_text(source)
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "one canonical"):
                build.read_web_assets(self.source)

    def test_one_complete_inventory_and_archive_cover_compatibility_assets(self):
        assets = build.read_web_assets(self.source)
        for name, data in assets.items():
            (self.output / name).write_bytes(data)
        inventory = build.package_file_inventory(self.output)
        self.assertEqual({row["path"] for row in inventory}, set(assets))
        for row in inventory:
            self.assertEqual(row["bytes"], len(assets[row["path"]]))
            self.assertEqual(row["sha256"], build.hashlib.sha256(assets[row["path"]]).hexdigest())
        manifest = {"schemaVersion": 1, "files": inventory}
        build.write_json(self.output / "manifest.json", manifest)
        self.assertEqual(build.package_file_inventory(self.output), inventory)
        archive = build.package_archive(self.output)
        with zipfile.ZipFile(archive) as zipped:
            self.assertEqual(set(zipped.namelist()), set(assets) | {"manifest.json"})
            self.assertEqual(json.loads(zipped.read("manifest.json")), manifest)
            self.assertEqual(zipped.read("i51-blink.c"), assets["i51-blink.c"])
            self.assertEqual(zipped.read("pascal-debug-map.mjs"),
                             (self.source / "examples/brickwright/pascal-debug-map.mjs").read_bytes())

    def test_external_em_package_omits_pascal_example(self):
        self.assertNotIn("pascal-debug-map.mjs", build.read_web_assets(self.source, external_only=True))

    def test_cleanup_recognises_new_assets(self):
        for name in build.read_web_assets(self.source):
            (self.output / name).write_bytes(b"old")
        build.clear_generated_package(self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_completed_legacy_package_migrates_without_old_filesystems(self):
        build.write_json(self.output / "manifest.json", {"schemaVersion": 1, "kind": "ack-wasm-i51"})
        for name in ("ack-i51.mjs", "worker.mjs", "index.html", "blink.c",
                     "fs-common.json", "fs-stc12.json", "fs-z80bench.json", "stage-i51-be.wasm"):
            (self.output / name).write_bytes(b"legacy")
        build.clear_generated_package(self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_legacy_named_user_files_without_identity_are_preserved(self):
        for name in ("blink.c", "fs-common.json", "ack-driver.wasm"):
            (self.output / name).write_bytes(b"preserve")
        with self.assertRaisesRegex(ValueError, "unrelated file"):
            build.clear_generated_package(self.output)
        self.assertEqual(len(list(self.output.iterdir())), 3)


class CompatibilityCommand(unittest.TestCase):
    def setUp(self):
        specification = importlib.util.spec_from_file_location("legacy_i51_build", scripts / "build-wasm-i51.py")
        self.compatibility = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(self.compatibility)

    def test_default_command_uses_canonical_builder_with_legacy_output(self):
        with mock.patch.object(self.compatibility.bw, "main", return_value=0) as canonical:
            self.assertEqual(self.compatibility.main([]), 0)
            canonical.assert_called_once_with(["--output", ".obj/wasm-i51/package"])

    def test_canonical_selection_and_explicit_output_pass_through(self):
        arguments = ["--jobs", "2", "--targets", "stc12", "z80bench",
                     "--output", ".obj/selected/package", "--emcc", "pinned-emcc"]
        with mock.patch.object(self.compatibility.bw, "main", return_value=0) as canonical:
            self.compatibility.main(arguments)
            canonical.assert_called_once_with(["--output", ".obj/wasm-i51/package", *arguments])

    def test_skip_native_is_rejected_before_builder_or_output_mutation(self):
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "manifest.json"
            marker.write_text("preserve existing package")
            with mock.patch.object(self.compatibility.bw, "main") as canonical:
                with contextlib.redirect_stderr(io.StringIO()) as diagnostics:
                    with self.assertRaises(SystemExit) as error:
                        self.compatibility.main(["--output", temporary, "--skip-native"])
                self.assertEqual(error.exception.code, 2)
                self.assertIn("native provenance", diagnostics.getvalue())
                canonical.assert_not_called()
                self.assertEqual(marker.read_text(), "preserve existing package")


if __name__ == "__main__":
    unittest.main()
