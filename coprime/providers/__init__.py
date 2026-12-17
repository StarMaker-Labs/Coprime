"""Provider discovery.

Every module in this package whose name doesn't start with an underscore is imported
automatically. To add a provider, copy _template.py, rename it, and add its name to
`providers` in pipeline.toml. That's it.
"""
from __future__ import annotations

import importlib
import pkgutil

from coprime import telemetry
from coprime.providers.base import PROVIDERS, Provider

DEGRADED: dict[str, str] = {}  # providers that failed to import, and why


def discover() -> None:
    for module in pkgutil.iter_modules(__path__):
        if module.name.startswith("_") or module.name == "base":
            continue
        try:
            importlib.import_module(f"{__name__}.{module.name}")
        except Exception as error:  # resilient by design: one bad provider never takes down the rest
            DEGRADED[module.name] = repr(error)
            telemetry.event("provider.degraded", provider=module.name, error=repr(error))


discover()

__all__ = ["DEGRADED", "PROVIDERS", "Provider"]
