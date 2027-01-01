"""The omni router: any observation, any provider, one interface."""
from __future__ import annotations

from coprime import telemetry
from coprime.providers import PROVIDERS
from coprime.types import Observation

FALLBACK = "local"


class NoRoute(RuntimeError):
    """No provider could serve the observation.

    Raised only when the chain completes with nothing available. A failure from
    `FALLBACK` itself is re-raised chained instead, so "nothing upstream was
    available" and "the canonical path is broken" stay distinguishable.
    """


class OmniRouter:
    """Tries providers in order and falls through on failure. Ends at the local provider."""

    def __init__(self, order: list[str] | None = None):
        # Filters by *registration*, not availability: availability is deferred to
        # route time, so provider order stays stable across environments.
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
                if name == FALLBACK:
                    # The canonical path is broken, not unavailable. Surface it.
                    raise NoRoute(
                        f"fallback provider {FALLBACK!r} raised while serving {observation!r}"
                    ) from error
        raise NoRoute(f"no provider could serve {observation!r}")

# Next: capability-aware routing, cost-aware routing, learned routing.
#
# Idea, recorded so it is not lost (Halloran, PR #16 review): filter `order` by
# availability at construction time, not just by registration. Attractive because a
# caller asking for `['minicpm-o', 'local']` would get a chain that only contains
# providers that can actually serve the observation. Cost: `self.order` becomes
# environment-dependent, so the same order can produce different chains depending on
# which endpoints happen to be up. That deserves its own PR and its own tests, plus a
# way to report what was filtered out, rather than a silent fix smuggled into a
# provider integration.
