"""The omni router: any observation, any provider, one interface."""
from __future__ import annotations

from coprime import telemetry
from coprime.providers import PROVIDERS
from coprime.types import Observation

FALLBACK = "local"


class NoRoute(RuntimeError):
    """No provider could serve the observation."""


class OmniRouter:
    """Tries providers in order and falls through on failure. Ends at the local provider."""

    def __init__(self, order: list[str] | None = None):
        self.order = [name for name in (order or []) if name in PROVIDERS.names()]
        if FALLBACK not in self.order:
            self.order.append(FALLBACK)

    def route(self, observation: Observation) -> str:
        for name in self.order:
            provider = PROVIDERS.resolve(name)()
            try:
                if not provider.available():
                    continue
                with telemetry.span("router.infer", provider=name):
                    return provider.infer(observation)
            except Exception as error:
                telemetry.event("router.fallthrough", provider=name, error=repr(error))
        raise NoRoute(f"no provider could serve {observation!r}")

# Next: capability-aware routing, cost-aware routing, learned routing.
