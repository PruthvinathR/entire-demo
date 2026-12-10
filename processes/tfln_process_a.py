"""Validation plugin for the tfln_process_a fabrication process (TFLN)."""

from .base import ProcessValidator, register


@register("tfln_process_a")
class TflnProcessAValidator(ProcessValidator):
    """No tfln_process_a-specific rules yet; uses the shared range checks.

    Override check_material or check_wavelength here to add rules that only
    apply to this process.
    """
