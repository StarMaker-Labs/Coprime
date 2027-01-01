"""Fallback transparency in the omni router.

`route()` catches provider failures and falls through. That is correct for every
provider upstream of `local`. It is *not* correct for `local` itself: when the
canonical path raises, `NoRoute` made "nothing upstream was available" and "the
canonical path is broken" indistinguishable. All of our reference labels derive
from that one canonical path (#11), so it has to be allowed to fail loudly.
"""
from __future__ import annotations

import pytest

from coprime.providers import PROVIDERS
from coprime.router import FALLBACK, NoRoute, OmniRouter
from coprime.types import Observation

RAISER = "test-raising-provider"


class _Raiser:
    name = RAISER

    def available(self) -> bool:
        return True

    def infer(self, observation: Observation) -> str:
        raise ValueError("raising provider is down")


class _Broken:
    name = FALLBACK

    def available(self) -> bool:
        return True

    def infer(self, observation: Observation) -> str:
        raise KeyError("canonical path is broken")


def _install(monkeypatch, providers: dict[str, type]):
    """Point the registry at a fixed provider set for one test."""
    monkeypatch.setattr(PROVIDERS, "names", lambda: list(providers))
    monkeypatch.setattr(PROVIDERS, "resolve", lambda name: providers[name])


def test_upstream_failure_still_falls_through(monkeypatch):
    _install(monkeypatch, {RAISER: _Raiser, FALLBACK: _Broken})
    # `local` raises here too, so the chain has no route at all -> NoRoute
    with pytest.raises(NoRoute):
        OmniRouter(order=[RAISER, FALLBACK]).route(Observation(value=42))


def test_fallback_failure_raises_the_fallback_error(monkeypatch):
    """The interesting case: upstream is merely unavailable, the canonical path
    raises. We must surface the canonical path's error, not `NoRoute`."""
    _install(monkeypatch, {RAISER: _Raiser, FALLBACK: _Broken})
    with pytest.raises(NoRoute) as excinfo:
        OmniRouter(order=[RAISER, FALLBACK]).route(Observation(value=42))
    assert isinstance(excinfo.value.__cause__, KeyError)
    assert "canonical path is broken" in str(excinfo.value.__cause__)


def test_no_route_when_everything_is_upstream_only(monkeypatch):
    """`NoRoute` means the chain completed with nothing available. A chain that
    never reaches `local` and has no fallback left raises NoRoute, not the last
    provider's error — the distinction above depends on FALLBACK being terminal."""
    _install(monkeypatch, {RAISER: _Raiser})

    class _Unavailable:
        name = FALLBACK

        def available(self) -> bool:
            return False

        def infer(self, observation: Observation) -> str:
            raise AssertionError("should not be called")

    _install(monkeypatch, {RAISER: _Raiser, FALLBACK: _Unavailable})
    with pytest.raises(NoRoute) as excinfo:
        OmniRouter(order=[RAISER, FALLBACK]).route(Observation(value=42))
    assert excinfo.value.__cause__ is None
    assert "no provider could serve" in str(excinfo.value)
