"""Provider registration and fallthrough for MiniCPM-o.

The point of these tests is that conformance never depends on MiniCPM-o being
reachable. It never is, in CI.
"""
from __future__ import annotations

from coprime import telemetry
from coprime.providers import PROVIDERS
from coprime.providers.minicpm import OMNI_MODALITIES, MiniCPMProvider
from coprime.router import FALLBACK, OmniRouter
from coprime.types import Observation


def test_provider_is_registered():
    assert "minicpm-o" in PROVIDERS.names()


def test_unavailable_without_endpoint():
    provider = PROVIDERS.resolve("minicpm-o")()
    # no COPRIME_MINICPM_URL / COPRIME_MINICPM_WEIGHTS in the test env
    assert provider.available() is False


def test_router_falls_through_to_local():
    # `value` is typed int on Observation; the canonical observation is int-valued.
    router = OmniRouter(order=["minicpm-o", FALLBACK])
    observation = Observation(value=42)
    assert router.route(observation) == PROVIDERS.resolve(FALLBACK)().infer(observation)


def test_router_filters_by_registration_not_availability():
    # `does-not-exist` is dropped at construction because it is not registered.
    # `minicpm-o` *is* registered, so it survives even though it is unavailable
    # here; availability is deferred to route time. See the note in router.py.
    router = OmniRouter(order=["does-not-exist", "minicpm-o"])
    assert router.order == ["minicpm-o", FALLBACK]


def test_modality_downgrade_is_instrumented(monkeypatch):
    events: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        telemetry,
        "event",
        lambda name, **fields: events.append((name, fields)),
    )

    provider = MiniCPMProvider()
    # the default core-path tag is not in OMNI_MODALITIES, so it rides as text
    assert provider._modality(Observation(value=42)) == "text"
    downgrades = [fields for name, fields in events if name == "provider.minicpm.modality_downgrade"]
    assert downgrades == [{"from": "integer", "to": "text"}]


def test_known_modality_does_not_downgrade(monkeypatch):
    events: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        telemetry,
        "event",
        lambda name, **fields: events.append((name, fields)),
    )

    provider = MiniCPMProvider()
    assert provider._modality(Observation(value=42, modality="image")) == "image"
    assert not [
        name for name, _ in events if name == "provider.minicpm.modality_downgrade"
    ]
    assert "image" in OMNI_MODALITIES
