"""Per-process validation plugins.

Every module in this package is imported on first import, so adding a
process plugin means adding one module that defines a ``ProcessValidator``
subclass decorated with ``@register("<process name>")``. No other file needs
to change. Ranges still come from ``process_ranges.json``, never from plugins.
"""

import importlib
import pkgutil

from .base import (
    ProcessValidator,
    register,
    registered_validators,
    unregister,
    validator_class_for,
)

__all__ = [
    "ProcessValidator",
    "register",
    "registered_validators",
    "unregister",
    "validator_class_for",
]


def _load_plugins():
    for module in pkgutil.iter_modules(__path__):
        if module.name != "base":
            importlib.import_module(f"{__name__}.{module.name}")


_load_plugins()
