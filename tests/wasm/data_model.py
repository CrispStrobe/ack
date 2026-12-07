#!/usr/bin/env python3
"""Independent controls for source-bound default-layout capability metadata."""

from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from target_data_model import descriptor_data_model, validate_data_model, verify_data_model


@contextmanager
def fixture(target="linux386"):
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        for path in ("lib/descr/fe", "plat/" + target + "/descr"):
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / path).read_bytes())
        yield root, root / ("plat/" + target + "/descr")


class MaintainedModels(unittest.TestCase):
    def test_all_current_descriptors_match_independent_expected_models(self):
        # Literal model/architecture expectations do not use the adapter's
        # variable resolution or a second descriptor parser as their oracle.
        expected = {
            "eater65c02": (2, 2, "mos6500"),
            "cpm": (2, 2, "i80"), "em22": (2, 2, "em22"),
            "em24": (2, 4, "em24"), "em44": (4, 4, "em44"),
            "emvm": (2, 2, "em22"), "linux386": (4, 4, "i386"),
            "linux68000": (4, 4, "m68k4"),
            "linux68k": (4, 4, "m68020"), "linuxmips": (4, 4, "mips"),
            "linuxppc": (4, 4, "powerpc"), "mcs51": (2, 2, "i51"),
            "minix68k": (2, 4, "m68k2"), "msdos386": (4, 4, "i386"),
            "msdos86": (2, 2, "i86"), "osx386": (4, 4, "i386"),
            "osxppc": (4, 4, "powerpc"), "pc86": (2, 2, "i86"),
            "pdpv7": (2, 2, "pdp"), "rpi": (4, 4, "vc4"),
            "stc12": (2, 2, "i51"), "stc15": (2, 2, "i51"),
            "stc15w": (2, 2, "i51"), "stc89": (2, 2, "i51"),
            "z80bench": (2, 2, "i80"), "z80native": (2, 2, "z80"),
        }
        catalog = json.loads((ROOT / "wasm/targets.json").read_text())
        self.assertEqual(set(catalog["targets"]), set(expected))
        q_targets = {"linux386", "linux68k", "msdos386", "osx386"}
        narrow_float_targets = {"mcs51", "rpi", "stc12", "stc15", "stc15w", "stc89"}
        for target, (word, pointer, architecture) in expected.items():
            with self.subTest(target=target):
                model = descriptor_data_model(ROOT, target)
                validate_data_model(model, target)
                verify_data_model(ROOT, target, model)
                self.assertEqual(model["em"], {"wordBytes": word, "pointerBytes": pointer})
                self.assertEqual(model["architecture"], architecture)
                self.assertEqual(model["c"]["pointer"]["bytes"], pointer)
                self.assertEqual(model["c"]["short"]["bytes"], 2)
                self.assertEqual(model["c"]["int"]["bytes"], word)
                self.assertEqual(model["c"]["long"]["bytes"], 4)
                self.assertEqual(model["c"]["float"]["bytes"], 4)
                double = 4 if target in narrow_float_targets else 8
                self.assertEqual(model["c"]["double"]["bytes"], double)
                self.assertEqual(model["c"]["longDouble"]["bytes"], double)
                self.assertEqual(model["c"]["longLong"],
                                 {"bytes": 8, "alignmentBytes": 4} if target in q_targets else None)
                for name in ("descriptor", "frontend"):
                    reference = model[name]
                    self.assertEqual(reference["sha256"],
                                     hashlib.sha256((ROOT / reference["path"]).read_bytes()).hexdigest())

    def test_alignments_are_not_inferred_from_isa_or_storage_width(self):
        cases = (("em44", "double", 8, 4), ("linux386", "double", 8, 8),
                 ("osxppc", "double", 8, 4), ("msdos386", "int", 4, 2),
                 ("minix68k", "long", 4, 2), ("stc89", "double", 4, 2),
                 ("rpi", "double", 4, 4), ("em24", "pointer", 4, 2),
                 ("msdos386", "pointer", 4, 2), ("linux386", "pointer", 4, 4))
        for target, name, size, alignment in cases:
            with self.subTest(target=target, name=name):
                self.assertEqual(descriptor_data_model(ROOT, target)["c"][name],
                                 {"bytes": size, "alignmentBytes": alignment})

    def test_eight_byte_float_does_not_add_long_long_or_wide_pointers(self):
        em = descriptor_data_model(ROOT, "em24")
        self.assertEqual(em["em"], {"wordBytes": 2, "pointerBytes": 4})
        self.assertEqual(em["c"]["double"]["bytes"], 8)
        self.assertIsNone(em["c"]["longLong"])

    def test_mantissa_flag_does_not_become_a_storage_size(self):
        pdp = descriptor_data_model(ROOT, "pdpv7")
        self.assertEqual(pdp["c"]["double"], {"bytes": 8, "alignmentBytes": 2})
        self.assertIsNone(pdp["c"]["longLong"])


class DescriptorControls(unittest.TestCase):
    def test_unresolved_cyclic_expression_duplicate_and_wide_values_fail(self):
        changes = (
            ("var p={w}", "var p={missing}"),
            ("var w=4", "var w={p}"),
            ("var p={w}", "var p={w}+1"),
            ("var w=4", "var w=4\nvar w=2"),
            ("var w=4", "var w=4\nvar w =2"),
            ("var w=4", "var w=0"),
            ("var w=4", "var w=-4"),
            ("var w=4", "var w=8"),
            ("var wa=4", "var wa=3"),
            ("var pa={w}", "var pa={missing}"),
            ("var ARCH=i386", "var ARCH=unknown"),
            ("var PLATFORM=linux386", "var PLATFORM=linux68k"),
        )
        for before, after in changes:
            with self.subTest(after=after), fixture() as (root, path):
                text = path.read_text()
                self.assertEqual(text.count(before), 1)
                path.write_text(text.replace(before, after))
                with self.assertRaises(ValueError):
                    descriptor_data_model(root, "linux386")

    def test_new_frontend_flags_fail_instead_of_silently_using_old_layout(self):
        for flags in ("-Vi2.2", "-Vq8", "-Vrqq8.4", "-Vrq8.4q8.4", "-Vm53",
                      "-Vrq{missing}.4", "-Vrq{q?}.4", "-Vrq8.4n2", "-V", "-ansi"):
            with self.subTest(flags=flags), fixture() as (root, path):
                path.write_text(path.read_text().replace("-Vrq{q}.{qa}n1", flags))
                with self.assertRaises(ValueError):
                    descriptor_data_model(root, "linux386")

    def test_long_long_requires_actual_selection_not_just_q_variables(self):
        with fixture() as (root, path):
            path.write_text(path.read_text().replace("-Vrq{q}.{qa}n1", "-Vrn1"))
            self.assertIsNone(descriptor_data_model(root, "linux386")["c"]["longLong"])

    def test_optimization_mapflag_cannot_change_the_default_c_layout(self):
        # This changes the real driver at -O0/-O1 without touching the args
        # template or descriptor sizes. The original adapter accepted it and
        # incorrectly advertised a four-byte C int.
        with fixture() as (root, _):
            path = root / "lib/descr/fe"
            path.write_text(path.read_text().replace(
                "name cem\n", "name cem\n\tmapflag -O* CEM_F={CEM_F?} -Vi2.2\n"))
            with self.assertRaisesRegex(ValueError, "mapflag contract"):
                descriptor_data_model(root, "linux386")

    def test_platform_and_other_frontend_stages_cannot_override_layout_inputs(self):
        for location in ("platform", "frontend"):
            for assignment in ("CEM_F={CEM_F?} -Vi2.2", "CC_ALIGN=-Vi2.2", "wa=2",
                               "PLATFORM=linux68k", "ARCH=em22", "q =4", "LFLAG=-Vi2.2"):
                with self.subTest(location=location, assignment=assignment), fixture() as (root, descriptor):
                    path = descriptor if location == "platform" else root / "lib/descr/fe"
                    stage = "name be\n" if location == "platform" else "name cpp\n"
                    text = path.read_text()
                    self.assertEqual(text.count(stage), 1)
                    path.write_text(text.replace(stage, stage + "\tmapflag -O* " + assignment + "\n"))
                    with self.assertRaisesRegex(ValueError, "unreviewed mapflag"):
                        descriptor_data_model(root, "linux386")

    def test_mapflag_cannot_override_an_indirect_layout_variable(self):
        for location in ("platform", "frontend"):
            with self.subTest(location=location), fixture() as (root, descriptor):
                descriptor.write_text(descriptor.read_text().replace("var w=4", "var word=4\nvar w={word}"))
                self.assertEqual(descriptor_data_model(root, "linux386")["c"]["int"]["bytes"], 4)
                path = descriptor if location == "platform" else root / "lib/descr/fe"
                stage = "name be\n" if location == "platform" else "name cpp\n"
                path.write_text(path.read_text().replace(stage, stage + "\tmapflag -O* word=2\n"))
                with self.assertRaisesRegex(ValueError, "unreviewed mapflag"):
                    descriptor_data_model(root, "linux386")

    def test_unknown_optional_overrides_and_frontend_template_fail(self):
        with fixture() as (root, path):
            original = path.read_text()
            for added in ("var CEM_F=-Vi2.2", "var LFLAG=-Vi2.2", "name cem\nend"):
                with self.subTest(added=added):
                    path.write_text(original + "\n" + added + "\n")
                    with self.assertRaises(ValueError):
                        descriptor_data_model(root, "linux386")
        with fixture() as (root, _):
            path = root / "lib/descr/fe"
            original = path.read_text()
            for changed in (original.replace("i{w}.{wa}", "i{s}.{sa}"),
                            original + "\nvar CC_ALIGN=-Vi2.2\n",
                            original + "\nname cem\nend\n"):
                with self.subTest(changed=changed[-60:]):
                    path.write_text(changed)
                    with self.assertRaises(ValueError):
                        descriptor_data_model(root, "linux386")

    def test_target_path_controls(self):
        for target in ("../linux386", "linux386/../../", "", None, 4):
            with self.subTest(target=target), self.assertRaises(ValueError):
                descriptor_data_model(ROOT, target)


class DeclarationControls(unittest.TestCase):
    def test_unknown_version_fields_profiles_and_inconsistent_widths_fail(self):
        mutations = (
            lambda m: m.update(schemaVersion=2),
            lambda m: m.update(schemaVersion=True),
            lambda m: m.update(unreviewed=True),
            lambda m: m.update(profile="ack-cpm-default"),
            lambda m: m.update(architecture="x86_64"),
            lambda m: m["em"].update(wordBytes=8, pointerBytes=8),
            lambda m: m["em"].update(pointerBytes=2),
            lambda m: m["em"].update(wordBytes=True),
            lambda m: m["c"]["int"].update(bytes=2),
            lambda m: m["c"]["pointer"].update(bytes=2, alignmentBytes=2),
            lambda m: m["c"]["long"].update(bytes=8),
            lambda m: m["c"]["double"].update(alignmentBytes=16),
            lambda m: m["c"]["double"].update(alignmentBytes=True),
            lambda m: m["c"]["longDouble"].update(bytes=4, alignmentBytes=4),
            lambda m: m["c"].update(longLong={"bytes": 4, "alignmentBytes": 4}),
            lambda m: m["c"]["short"].update(qualification="passed"),
            lambda m: m["descriptor"].update(path="plat/cpm/descr"),
            lambda m: m["descriptor"].update(sha256="A" * 64),
            lambda m: m["frontend"].update(path="lib/descr/other"),
        )
        baseline = descriptor_data_model(ROOT, "linux386")
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                model = deepcopy(baseline)
                mutate(model)
                with self.assertRaises(ValueError):
                    validate_data_model(model, "linux386")

    def test_named_em_architecture_must_match_model(self):
        model = descriptor_data_model(ROOT, "em24")
        model["em"]["pointerBytes"] = 2
        with self.assertRaises(ValueError):
            validate_data_model(model, "em24")

    def test_stale_digest_and_rehashed_contradictory_layout_fail_source_verification(self):
        baseline = descriptor_data_model(ROOT, "linux386")
        for field in ("descriptor", "frontend"):
            with self.subTest(field=field):
                model = deepcopy(baseline)
                model[field]["sha256"] = "0" * 64
                validate_data_model(model, "linux386")
                with self.assertRaisesRegex(ValueError, "differs from current"):
                    verify_data_model(ROOT, "linux386", model)
        model = deepcopy(baseline)
        model["c"]["double"]["alignmentBytes"] = 4
        validate_data_model(model, "linux386")
        with self.assertRaisesRegex(ValueError, "differs from current"):
            verify_data_model(ROOT, "linux386", model)

    def test_changed_descriptor_or_frontend_bytes_invalidate_prior_metadata(self):
        for field in ("descriptor", "frontend"):
            with self.subTest(field=field), fixture() as (root, descriptor):
                model = descriptor_data_model(root, "linux386")
                path = descriptor if field == "descriptor" else root / "lib/descr/fe"
                path.write_bytes(path.read_bytes() + b"\n# source identity changed\n")
                with self.assertRaisesRegex(ValueError, "differs from current"):
                    verify_data_model(root, "linux386", model)


if __name__ == "__main__":
    unittest.main()
