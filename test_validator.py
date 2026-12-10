"""Unit tests for validator.py. Run with: python3 -m unittest -v"""

import json
import tempfile
import unittest
from pathlib import Path

from processes import (
    ProcessValidator,
    register,
    registered_validators,
    unregister,
)
from processes.si_process_a import SiProcessAValidator
from processes.sin_process_a import SinProcessAValidator
from processes.tfln_process_a import TflnProcessAValidator
from validator import (
    DEFAULT_RANGES_PATH,
    get_process_validator,
    load_process_ranges,
    validate_file,
    validate_wavelength,
)

DEMO_RANGES = {
    "si_process_a": {"Si": (1200, 1600)},
    "sin_process_a": {"SiN": (400, 1600)},
    "tfln_process_a": {"TFLN": (600, 1600)},
}

# Two processes sharing materials with different ranges, plus a process
# offering more than one material.
MULTI_PROCESS_RANGES = {
    "si_process_a": {"Si": (1200, 1600)},
    "si_process_b": {"Si": (1500, 1600), "SiN": (1200, 1600)},
    "sin_process_a": {"SiN": (400, 1600)},
}


def spec(process, material, wavelength):
    return {"process": process, "material": material, "wavelength_nm": wavelength}


def all_entries(ranges):
    for process, materials in ranges.items():
        for material, bounds in materials.items():
            yield process, material, bounds


class TestDefaultConfig(unittest.TestCase):
    def test_default_file_has_demo_ranges(self):
        self.assertEqual(load_process_ranges(), DEMO_RANGES)

    def test_default_ranges_used_when_none_given(self):
        self.assertEqual(validate_wavelength(spec("si_process_a", "Si", 1550)), [])
        self.assertEqual(
            len(validate_wavelength(spec("si_process_a", "Si", 1000))), 1
        )


class TestWavelengthRanges(unittest.TestCase):
    def assertValid(self, s, ranges=DEMO_RANGES):
        self.assertEqual(validate_wavelength(s, ranges), [])

    def assertInvalid(self, s, fragment, ranges=DEMO_RANGES):
        errors = validate_wavelength(s, ranges)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn(fragment, errors[0])

    def test_within_range(self):
        self.assertValid(spec("si_process_a", "Si", 1550))
        self.assertValid(spec("sin_process_a", "SiN", 850))
        self.assertValid(spec("tfln_process_a", "TFLN", 1064.5))

    def test_bounds_are_inclusive(self):
        for process, material, (low, high) in all_entries(MULTI_PROCESS_RANGES):
            with self.subTest(process=process, material=material):
                self.assertValid(spec(process, material, low), MULTI_PROCESS_RANGES)
                self.assertValid(spec(process, material, high), MULTI_PROCESS_RANGES)

    def test_just_outside_bounds(self):
        for process, material, (low, high) in all_entries(MULTI_PROCESS_RANGES):
            with self.subTest(process=process, material=material):
                for value in (low - 0.1, high + 0.1):
                    self.assertInvalid(
                        spec(process, material, value), "outside", MULTI_PROCESS_RANGES
                    )

    def test_same_material_differs_by_process(self):
        # 1310 nm Si is fine in process A but not in process B.
        self.assertValid(spec("si_process_a", "Si", 1310), MULTI_PROCESS_RANGES)
        self.assertInvalid(
            spec("si_process_b", "Si", 1310),
            "for process 'si_process_b'",
            MULTI_PROCESS_RANGES,
        )
        # 900 nm SiN is fine in sin_process_a but not in si_process_b.
        self.assertValid(spec("sin_process_a", "SiN", 900), MULTI_PROCESS_RANGES)
        self.assertInvalid(
            spec("si_process_b", "SiN", 900), "outside", MULTI_PROCESS_RANGES
        )

    def test_process_with_several_materials(self):
        self.assertValid(spec("si_process_b", "Si", 1550), MULTI_PROCESS_RANGES)
        self.assertValid(spec("si_process_b", "SiN", 1310), MULTI_PROCESS_RANGES)

    def test_error_message_names_range_and_process(self):
        errors = validate_wavelength(spec("si_process_a", "Si", 900), DEMO_RANGES)
        self.assertEqual(
            errors,
            [
                "Wavelength 900 nm is outside the Si range [1200, 1600] nm "
                "for process 'si_process_a'"
            ],
        )


class TestBadInput(unittest.TestCase):
    def errors(self, s, ranges=DEMO_RANGES):
        return validate_wavelength(s, ranges)

    def test_unknown_process(self):
        errors = self.errors(spec("gaas_process", "Si", 1550))
        self.assertEqual(len(errors), 1)
        self.assertIn("Unknown process 'gaas_process'", errors[0])

    def test_material_not_in_process(self):
        # SiN is a known material elsewhere, but not offered by si_process_a.
        errors = self.errors(spec("si_process_a", "SiN", 1550))
        self.assertEqual(len(errors), 1)
        self.assertIn("not available in process 'si_process_a'", errors[0])
        self.assertIn("supported: Si", errors[0])

    def test_names_are_case_sensitive(self):
        self.assertIn(
            "not available", self.errors(spec("si_process_a", "si", 1550))[0]
        )
        self.assertIn(
            "Unknown process", self.errors(spec("SI_PROCESS_A", "Si", 1550))[0]
        )

    def test_missing_fields(self):
        full = spec("si_process_a", "Si", 1550)
        for field in full:
            with self.subTest(field=field):
                partial = {k: v for k, v in full.items() if k != field}
                self.assertEqual(
                    self.errors(partial), [f"Missing required field '{field}'"]
                )
        self.assertEqual(len(self.errors({})), 3)

    def test_non_numeric_wavelength(self):
        for bad in ["1550", True, float("nan"), float("inf"), [1550]]:
            with self.subTest(value=bad):
                self.assertIn(
                    "must be a number",
                    self.errors(spec("si_process_a", "Si", bad))[0],
                )

    def test_reports_all_field_errors_at_once(self):
        self.assertEqual(len(self.errors(spec("si_process_a", "GaAs", "x"))), 2)
        # An unknown process is reported once; the material is not judged
        # against a process that does not exist.
        self.assertEqual(len(self.errors(spec("nope", "GaAs", "x"))), 2)

    def test_spec_not_a_dict(self):
        self.assertEqual(self.errors([1, 2]), ["Spec must be a JSON object"])


class TestConfigurableRanges(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write_json(self, name, data):
        path = Path(self.tmp.name) / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_custom_ranges_override_defaults(self):
        custom = {"si_process_a": {"Si": (1500, 1600)}}
        self.assertEqual(
            len(validate_wavelength(spec("si_process_a", "Si", 1310), custom)), 1
        )
        self.assertIn(
            "Unknown process",
            validate_wavelength(spec("sin_process_a", "SiN", 900), custom)[0],
        )

    def test_config_file_with_same_material_in_two_processes(self):
        path = self.write_json(
            "r.json",
            {
                "si_process_a": {"Si": {"min_nm": 1200, "max_nm": 1600}},
                "si_process_b": {"Si": {"min_nm": 1500, "max_nm": 1600}},
            },
        )
        ranges = load_process_ranges(path)
        self.assertEqual(
            ranges,
            {"si_process_a": {"Si": (1200, 1600)}, "si_process_b": {"Si": (1500, 1600)}},
        )
        self.assertEqual(validate_wavelength(spec("si_process_a", "Si", 1310), ranges), [])
        self.assertEqual(
            len(validate_wavelength(spec("si_process_b", "Si", 1310), ranges)), 1
        )

    def test_comment_keys_ignored(self):
        path = self.write_json(
            "r.json", {"_comment": "x", "p": {"Si": {"min_nm": 1, "max_nm": 2}}}
        )
        self.assertEqual(load_process_ranges(path), {"p": {"Si": (1, 2)}})

    def test_malformed_config_rejected(self):
        bad_configs = [
            {"p": {"Si": {"min_nm": 1200}}},
            {"p": {"Si": [1200, 1600]}},
            {"p": {"Si": {"min_nm": 1600, "max_nm": 1200}}},
            {"p": {"Si": {"min_nm": "1200", "max_nm": 1600}}},
            {"p": {}},
            {"p": [1200, 1600]},
            # Old material-only format must not be silently accepted.
            {"Si": {"min_nm": 1200, "max_nm": 1600}},
        ]
        for i, cfg in enumerate(bad_configs):
            with self.subTest(config=cfg):
                path = self.write_json(f"bad{i}.json", cfg)
                with self.assertRaises(ValueError):
                    load_process_ranges(path)


class TestProcessPlugins(unittest.TestCase):
    def register_temporarily(self, name, cls):
        register(name)(cls)
        self.addCleanup(unregister, name)
        return cls

    def test_each_demo_process_has_its_own_plugin(self):
        expected = {
            "si_process_a": SiProcessAValidator,
            "sin_process_a": SinProcessAValidator,
            "tfln_process_a": TflnProcessAValidator,
        }
        registry = registered_validators()
        for process, cls in expected.items():
            with self.subTest(process=process):
                self.assertIs(registry[process], cls)
                self.assertIs(get_process_validator(process, DEMO_RANGES).__class__, cls)
                self.assertEqual(cls.process_name, process)

    def test_plugins_are_built_from_config_ranges(self):
        custom = {"si_process_a": {"Si": (1500, 1600)}}
        plugin = get_process_validator("si_process_a", custom)
        self.assertIsInstance(plugin, SiProcessAValidator)
        self.assertEqual(plugin.ranges, {"Si": (1500, 1600)})

    def test_config_process_without_plugin_uses_base_class(self):
        plugin = get_process_validator("si_process_b", MULTI_PROCESS_RANGES)
        self.assertIs(type(plugin), ProcessValidator)
        self.assertEqual(plugin.process_name, "si_process_b")

    def test_plugin_without_config_entry_is_unknown_process(self):
        self.register_temporarily("unconfigured", type("X", (ProcessValidator,), {}))
        errors = validate_wavelength(spec("unconfigured", "Si", 1550), DEMO_RANGES)
        self.assertIn("Unknown process 'unconfigured'", errors[0])

    def test_plugin_can_add_process_specific_rule(self):
        class NoOBandValidator(ProcessValidator):
            def check_wavelength(self, material, wavelength_nm):
                errors = super().check_wavelength(material, wavelength_nm)
                if 1260 <= wavelength_nm <= 1360:
                    errors.append("O-band not supported")
                return errors

        self.register_temporarily("si_process_b", NoOBandValidator)
        self.assertEqual(
            validate_wavelength(spec("si_process_b", "SiN", 1310), MULTI_PROCESS_RANGES),
            ["O-band not supported"],
        )
        # Shared range check still runs.
        self.assertIn(
            "outside",
            validate_wavelength(spec("si_process_b", "Si", 1400), MULTI_PROCESS_RANGES)[0],
        )
        # Other processes using the same material are unaffected.
        self.assertEqual(
            validate_wavelength(spec("si_process_a", "Si", 1310), MULTI_PROCESS_RANGES), []
        )

    def test_plugin_hooks_only_see_valid_fields(self):
        calls = []

        class Spy(ProcessValidator):
            def check_material(self, material):
                calls.append(("material", material))
                return super().check_material(material)

            def check_wavelength(self, material, wavelength_nm):
                calls.append(("wavelength", wavelength_nm))
                return super().check_wavelength(material, wavelength_nm)

        self.register_temporarily("si_process_b", Spy)
        validate_wavelength(spec("si_process_b", "Si", "x"), MULTI_PROCESS_RANGES)
        validate_wavelength(spec("si_process_b", "GaAs", 1550), MULTI_PROCESS_RANGES)
        validate_wavelength({"process": "si_process_b"}, MULTI_PROCESS_RANGES)
        self.assertEqual(calls, [("material", "Si"), ("material", "GaAs")])

    def test_duplicate_registration_rejected(self):
        with self.assertRaises(ValueError):
            register("si_process_a")(type("Dup", (ProcessValidator,), {}))
        self.assertIs(registered_validators()["si_process_a"], SiProcessAValidator)

    def test_only_process_validator_subclasses_can_register(self):
        with self.assertRaises(TypeError):
            register("bad")(object)
        self.assertNotIn("bad", registered_validators())


class TestValidateFile(unittest.TestCase):
    def test_sample_component_is_valid(self):
        sample = Path(DEFAULT_RANGES_PATH).with_name("component.json")
        self.assertEqual(validate_file(sample), [])


if __name__ == "__main__":
    unittest.main()
