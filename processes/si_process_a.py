"""Validation plugin for the si_process_a fabrication process (Si)."""

from .base import ProcessValidator, register


@register("si_process_a")
class SiProcessAValidator(ProcessValidator):
    """No si_process_a-specific rules yet; uses the shared range checks.

    Override check_material or check_wavelength here to add rules that only
    apply to this process.
    """
