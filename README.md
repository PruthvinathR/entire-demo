# Component Spec Validator

A Python tool that validates component specs before they are passed into a simulation workflow, so bad or incomplete specs are caught early instead of failing mid-simulation.

## Project layout

| File | Purpose |
| --- | --- |
| `validator.py` | Public validation API; checks shared fields, then calls the process plugin |
| `processes/` | One validation plugin class per fabrication process |
| `process_ranges.json` | Allowed wavelength range per fabrication process and material (configurable) |
| `test_validator.py` | Unit tests for the validator |
| `component.json` | Example component spec used as input |
| `CLAUDE.md` | Guidance for Claude Code when working in this repo |

## Component spec

```json
{
  "name": "example_waveguide",
  "process": "sin_process_a",
  "material": "SiN",
  "wavelength_nm": 1310
}
```

## Wavelength validation

Wavelength ranges belong to a fabrication process, not to a material alone: the same material can have different ranges in different processes, and one process can offer several materials. A spec is valid when its process is known, the process offers its material, and the wavelength is within that process's range for the material (inclusive bounds).

The demo processes and ranges are illustrative only:

| Process | Material | Range (nm) |
| --- | --- | --- |
| `si_process_a` | Si | 1200–1600 |
| `sin_process_a` | SiN | 400–1600 |
| `tfln_process_a` | TFLN | 600–1600 |

To change a range, or add a process or material, edit `process_ranges.json`; no code change is needed. Its shape is process → material → `{"min_nm", "max_nm"}`:

```json
"si_process_b": {
  "Si":  {"min_nm": 1500, "max_nm": 1600},
  "SiN": {"min_nm": 1200, "max_nm": 1600}
}
```

Top-level keys starting with `_` are treated as comments.

## Process plugins

Each fabrication process has its own validator class in `processes/`, a subclass of `ProcessValidator` registered under the process name:

```python
# processes/si_process_b.py
from .base import ProcessValidator, register

@register("si_process_b")
class SiProcessBValidator(ProcessValidator):
    def check_wavelength(self, material, wavelength_nm):
        errors = super().check_wavelength(material, wavelength_nm)  # shared range check
        # ... rules that only apply to si_process_b
        return errors
```

Every module in `processes/` is imported automatically, so adding a file is enough. The process must also have ranges in `process_ranges.json`: ranges stay in config, and plugins only add rules. A process in the config with no plugin of its own is validated by the base class.

`validator.py` checks what every process shares (required fields, wavelength type, known process) before calling a plugin, so the hooks only see a present material and a finite numeric wavelength.

## Usage

```bash
python3 validator.py component.json   # prints OK, or INVALID lines and exits 1
```

From Python:

```python
from validator import validate_wavelength, load_process_ranges

errors = validate_wavelength(
    {"process": "si_process_a", "material": "Si", "wavelength_nm": 1550}
)
errors = validate_wavelength(spec, load_process_ranges("other_ranges.json"))
```

`validate_wavelength` returns a list of error messages; an empty list means the spec is valid.

## Tests

```bash
python3 -m unittest -v
```
