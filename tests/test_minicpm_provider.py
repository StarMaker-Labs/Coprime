"""Provider registration and fallthrough for MiniCPM-o.

The point of these tests is that conformance never depends on MiniCPM-o being
reachable. It never is, in CI.
"""
from __future__ import annotations

from coprime.providers import PROVIDERS
from coprime.router import FALLBACK, OmniRouter
from coprime.types import Observation


def test_provider_is_registered():
    assert "minicpm-o" in PROVIDERS.names()


def test_unavailable_without_endpoint():
    provider = PROVIDERS.resolve("minicpm-o")()
    # no COPRIME_MINICPM_URL / COPRIME_MINICPM_WEIGHTS in the test env
    assert provider.available() is False


def test_router_falls_through_to_local():
    router = OmniRouter(order=["minicpm-o", FALLBACK])
    observation = Observation(value="42")
    assert router.route(observation) == PROVIDERS.resolve(FALLBACK)().infer(observation)


def test_router_accepts_unknown_provider_name():
    router = OmniRouter(order=["does-not-exist", "minicpm-o"])
    assert router.order == [FALLBACK]
