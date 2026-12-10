"""Base class and registry for per-process validation plugins."""

_REGISTRY = {}


class ProcessValidator:
    """Validates the process-specific parts of a component spec.

    One instance is built per process in the config, given that process's
    ranges: a dict of material -> (min_nm, max_nm). Field presence and
    wavelength type are checked before a plugin is consulted, so plugins only
    see a material that is present and a wavelength that is a finite number.

    Subclass and decorate with ``@register("<process name>")`` to add rules
    for one process; override a hook and call ``super()`` to keep the shared
    checks. A process in the config with no registered subclass is validated
    by this base class.
    """

    process_name = None

    def __init__(self, process_name, ranges):
        self.process_name = process_name
        self.ranges = ranges

    def check_material(self, material):
        """Return errors if this process does not offer ``material``."""
        if material in self.ranges:
            return []
        supported = ", ".join(sorted(self.ranges))
        return [
            f"Material {material!r} is not available in process "
            f"{self.process_name!r}; supported: {supported}"
        ]

    def check_wavelength(self, material, wavelength_nm):
        """Return errors if ``wavelength_nm`` is outside the material's range.

        Called only after ``check_material`` passed. Bounds are inclusive.
        """
        low, high = self.ranges[material]
        if low <= wavelength_nm <= high:
            return []
        return [
            f"Wavelength {wavelength_nm} nm is outside the {material} range "
            f"[{low}, {high}] nm for process {self.process_name!r}"
        ]


def register(process_name):
    """Class decorator registering a ProcessValidator subclass for a process."""

    def decorator(cls):
        if not (isinstance(cls, type) and issubclass(cls, ProcessValidator)):
            raise TypeError(f"{cls!r} is not a ProcessValidator subclass")
        if process_name in _REGISTRY:
            raise ValueError(
                f"Process {process_name!r} already has a validator: "
                f"{_REGISTRY[process_name].__name__}"
            )
        _REGISTRY[process_name] = cls
        cls.process_name = process_name
        return cls

    return decorator


def unregister(process_name):
    """Remove a registered validator; returns the class, or None if absent."""
    return _REGISTRY.pop(process_name, None)


def registered_validators():
    """Return a copy of the registry: process name -> validator class."""
    return dict(_REGISTRY)


def validator_class_for(process_name):
    """Return the registered class for a process, or the base class."""
    return _REGISTRY.get(process_name, ProcessValidator)
