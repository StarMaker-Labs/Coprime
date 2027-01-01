"""Tests for the Agnes-3.1-Pro omni provider.

No network, no weights: registration, modality resolution, the context budget,
and the unavailable path that keeps conformance safe.
"""
from __future__ import annotations

import os
from types import SimpleNamespace

from coprime import telemetry
from coprime.providers import agnes
from coprime.providers.agnes import (
    CONTEXT_BUDGET_TOKENS,
    EXPERTS_ROUTED,
    EXPERTS_TOTAL,
    AgnesProvider,
    AgnesUnavailable,
    OMNI_MODALITIES,
    plan_request,
    resolve_modality,
)
from coprime.providers.base import PROVIDERS


class _Observation:
    def __init__(self, value: str, **attrs):
        self.value = value
        for key, item in attrs.items():
            setattr(self, key, item)


def _observation(value="hello", **attrs) -> _Observation:
    return _Observation(value, **attrs)


def test_provider_is_registered():
    assert "agnes-3.1-pro" in PROVIDERS.names()
    assert PROVIDERS.resolve("agnes-3.1-pro").name == "agnes-3.1-pro"


def test_known_modalities_pass_through():
    for tag in sorted(OMNI_MODALITIES):
        assert resolve_modality(_observation(modality=tag)) == tag


def test_unknown_modality_downgrades_to_text():
    events = []
    original = telemetry.event
    telemetry.event = lambda name, **kw: events.append((name, kw))
    try:
        result = resolve_modality(_observation(modality="hologram"))
    finally:
        telemetry.event = original
    assert result == "text"
    names = [name for name, _ in events]
    assert "provider.agnes.modality_downgrade" in names
    downgraded = dict(events[names.index("provider.agnes.modality_downgrade")][1])
    assert downgraded["from"] == "hologram"
    assert downgraded["to"] == "text"


def test_context_budget_under_and_over():
    under = plan_request(_observation("x" * 40), "http://example.test")
    assert under["context_policy"] == "native"
    assert under["experts"] == {"total": EXPERTS_TOTAL, "routed": EXPERTS_ROUTED}

    over = plan_request(
        _observation("x" * (CONTEXT_BUDGET_TOKENS * agnes.ROUGH_CHARS_PER_TOKEN + 4)),
        "http://example.test",
    )
    assert over["context_policy"] == "yarn_pass_through"


def test_plan_request_without_endpoint_raises():
    try:
        plan_request(_observation(), None)
    except AgnesUnavailable:
        pass
    else:  # pragma: no cover
        raise AssertionError("expected AgnesUnavailable")


def test_unavailable_without_configuration(monkeypatch=None):
    saved = {
        key: os.environ.pop(key, None)
        for key in ("COPRIME_AGNES_URL", "COPRIME_AGNES_WEIGHTS", "COPRIME_AGNES_SHARDS_DIR")
    }
    try:
        assert agnes._endpoint() is None
        assert AgnesProvider().available() is False
    finally:
        for key, value in saved.items():
            if value is not None:
                os.environ[key] = value
