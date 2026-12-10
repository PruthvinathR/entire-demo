# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Purpose

This project validates component specs (JSON) before they are handed to a simulation workflow.

## Files

- `validator.py`: validation logic.
- `process_ranges.json`: wavelength ranges in nm (inclusive), keyed by fabrication process, then material.
- `test_validator.py`: unit tests (stdlib `unittest`; pytest is not installed).
- `component.json`: sample component spec.

## Conventions

- Wavelength ranges are per fabrication process, not per material: the same material can have different ranges in different processes. Never key ranges by material alone.
- Ranges are data, not code. Never hardcode ranges in `validator.py`; change `process_ranges.json` or pass a `process_ranges` mapping.
- Validators return a list of error strings (empty = valid) rather than raising, so all problems in a spec are reported at once. A malformed config file, by contrast, raises `ValueError`.
- The demo process names and wavelength ranges are illustrative, not real process data.
- Run tests with `python3 -m unittest -v`.
