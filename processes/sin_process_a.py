"""Validation plugin for the sin_process_a fabrication process (SiN)."""

from .base import ProcessValidator, register


@register("sin_process_a")
class SinProcessAValidator(ProcessValidator):
    """No sin_process_a-specific rules yet; uses the shared range checks.

    Override check_material or check_wavelength here to add rules that only
    apply to this process.
    """
