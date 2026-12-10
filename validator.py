"""Validate component specs before they are passed into a simulation workflow.

Wavelength ranges belong to a fabrication process, not to a material alone:
the same material can have different ranges in different processes. Ranges
are data, not logic: they are loaded from ``process_ranges.json`` by default,
and any caller can pass its own mapping.

This module checks the parts of a spec that every process shares (field
presence, wavelength type, known process) and hands the process-specific
checks to a plugin class from the ``processes`` package.
"""

import json
import math
from pathlib import Path

from processes import validator_class_for

DEFAULT_RANGES_PATH = Path(__file__).with_name("process_ranges.json")


def load_process_ranges(path=DEFAULT_RANGES_PATH):
    """Load per-process, per-material wavelength ranges from a JSON file.

    The file maps process -> material -> {"min_nm": ..., "max_nm": ...}.
    Returns a dict of process -> {material -> (min_nm, max_nm)}. Top-level
    keys starting with "_" are treated as comments and skipped. Raises
    ValueError if an entry is malformed, so a bad config fails loudly instead
    of silently passing specs.
    """
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)

    ranges = {}
    for process, materials in raw.items():
        if process.startswith("_"):
            continue
        if not isinstance(materials, dict) or not materials:
            raise ValueError(
                f"Process {process!r} must map at least one material to a range"
            )
        ranges[process] = {
            material: _parse_range(process, material, bounds)
            for material, bounds in materials.items()
        }
    return ranges


def validate_wavelength(spec, process_ranges=None):
    """Check that a spec's wavelength is allowed for its process and material.

    ``spec`` is a dict with "process", "material" and "wavelength_nm".
    ``process_ranges`` maps process -> {material -> (min_nm, max_nm)}; when
    omitted, the default config file is loaded. Bounds are inclusive.

    Returns a list of error messages; an empty list means the spec is valid.
    """
    if process_ranges is None:
        process_ranges = load_process_ranges()

    if not isinstance(spec, dict):
        return ["Spec must be a JSON object"]

    errors = []
    process = spec.get("process")
    material = spec.get("material")
    wavelength = spec.get("wavelength_nm")

    plugin = None
    if process is None:
        errors.append("Missing required field 'process'")
    elif process not in process_ranges:
        known = ", ".join(sorted(process_ranges))
        errors.append(f"Unknown process {process!r}; expected one of: {known}")
    else:
        plugin = get_process_validator(process, process_ranges)

    if material is None:
        errors.append("Missing required field 'material'")
    elif plugin is not None:
        errors.extend(plugin.check_material(material))

    if wavelength is None:
        errors.append("Missing required field 'wavelength_nm'")
    elif not _is_number(wavelength):
        errors.append(f"'wavelength_nm' must be a number, got {wavelength!r}")

    if errors:
        return errors

    return plugin.check_wavelength(material, wavelength)


def get_process_validator(process, process_ranges):
    """Build the validator plugin for ``process`` from its configured ranges.

    Uses the class registered for the process, or the base ProcessValidator
    if the config names a process that has no plugin of its own.
    """
    cls = validator_class_for(process)
    return cls(process, process_ranges[process])


def validate_file(spec_path, process_ranges=None):
    """Load a component spec from a JSON file and validate it."""
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)
    return validate_wavelength(spec, process_ranges)


def _parse_range(process, material, bounds):
    where = f"{material!r} in process {process!r}"
    try:
        low, high = bounds["min_nm"], bounds["max_nm"]
    except (TypeError, KeyError):
        raise ValueError(
            f"Range for {where} must have 'min_nm' and 'max_nm'"
        ) from None
    if not (_is_number(low) and _is_number(high)) or low > high:
        raise ValueError(
            f"Invalid range for {where}: min_nm={low!r}, max_nm={high!r}"
        )
    return (low, high)


def _is_number(value):
    # bool is a subclass of int, but True/False are not wavelengths.
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


if __name__ == "__main__":
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else "component.json"
    problems = validate_file(path)
    if problems:
        for problem in problems:
            print(f"INVALID: {problem}")
        sys.exit(1)
    print(f"OK: {path}")
