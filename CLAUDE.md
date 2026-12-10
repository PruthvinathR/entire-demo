# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Purpose

This project validates component specs (JSON) before they are handed to a simulation workflow.

## Files

- `validator.py`: public API (`validate_wavelength`, `validate_file`, `load_process_ranges`). Checks the fields every process shares, then hands off to a process plugin.
- `processes/`: one plugin module per fabrication process. `base.py` has the `ProcessValidator` base class and the `@register` registry; every other module in the package is imported automatically.
- `process_ranges.json`: wavelength ranges in nm (inclusive), keyed by fabrication process, then material.
- `test_validator.py`: unit tests (stdlib `unittest`; pytest is not installed).
- `component.json`: sample component spec.

## Conventions

- Wavelength ranges are per fabrication process, not per material: the same material can have different ranges in different processes. Never key ranges by material alone.
- Each process plugin subclasses `ProcessValidator` and overrides `check_material` / `check_wavelength`, calling `super()` to keep the shared checks. A process listed in the config with no plugin uses the base class; a plugin whose process is not in the config is unknown. Plugins add rules; they never hold ranges.
- Ranges are data, not code. Never hardcode ranges in `validator.py`; change `process_ranges.json` or pass a `process_ranges` mapping.
- Validators return a list of error strings (empty = valid) rather than raising, so all problems in a spec are reported at once. A malformed config file, by contrast, raises `ValueError`.
- The demo process names and wavelength ranges are illustrative, not real process data.
- Run tests with `python3 -m unittest -v`.

<!-- entire-agent:begin -->
Read .entire/agent-guide.md for this repository's workflow, source inspection, and verification guidance.
@.entire/agent-guide.md
<!-- entire-agent:end -->
