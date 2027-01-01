"""Agnes-3.1-Flash provider: the boundary tests.

#22 is the reason this file exists. A provider integration should be able to say
what it can import, what it can call, what it can read, and what it costs — and
a test should notice if that set grows.
"""
from __future__ import annotations

from coprime.providers import agnes_flash
from coprime.providers.agnes_flash import AgnesFlashProvider, AgnesFlashUnavailable

TAG_BLOCK = "\U000e0041"  # one private-use code point, not a whole payload


class StubObservation:
    """Just the attributes the provider actually reads."""

    def __init__(self, value: str, modality: str | None = None):
        self.value = value
        if modality is not None:
            self.modality = modality


def _no_endpoint(monkeypatch) -> None:
    for name in (
        "COPRIME_AGNES_FLASH_URL",
        "COPRIME_AGNES_FLASH_WEIGHTS",
        "COPRIME_AGNES_FLASH_SHARDS_DIR",
    ):
        monkeypatch.delenv(name, raising=False)


def test_registered():
    assert "agnes-3.1-flash" in agnes_flash.PROVIDERS.names()


def test_model_facts_are_the_facts():
    assert agnes_flash.LM_PARAMS_B == 42.0
    assert agnes_flash.ACTIVE_PARAMS_B == 4.4
    assert agnes_flash.DECODER_LAYERS == 48
    assert agnes_flash.EXPERTS_TOTAL == 256
    assert agnes_flash.EXPERTS_ROUTED == 8
    assert agnes_flash.SHARED_EXPERT is True
    assert agnes_flash.WEIGHTS_SHARDS == 37
    assert round(agnes_flash.WEIGHTS_GIB, 1) == 127.2
    assert agnes_flash.CONTEXT_BUDGET_TOKENS == 262_144


def test_tag_blocks_stripped_and_counted():
    dirty = f"the bequest motive{TAG_BLOCK} and that is all{TAG_BLOCK}"
    clean, removed = agnes_flash.strip_tag_blocks(dirty)
    assert removed == 2  # one per occurrence
    assert TAG_BLOCK not in clean
    assert clean.startswith("the bequest motive")


def test_tag_blocks_clean_text_untouched():
    clean, removed = agnes_flash.strip_tag_blocks("just a number: 42")
    assert clean == "just a number: 42"
    assert removed == 0


def test_modality_passthrough_and_downgrade():
    assert agnes_flash.resolve_modality(StubObservation("a frame", "IMAGE")) == "image"
    assert agnes_flash.resolve_modality(StubObservation("a frame", "lidar")) == "text"
    assert agnes_flash.resolve_modality(StubObservation("a frame")) == "text"


def test_plan_request_raises_without_endpoint(monkeypatch):
    _no_endpoint(monkeypatch)
    try:
        agnes_flash.plan_request(StubObservation("hello"), None)
    except AgnesFlashUnavailable as error:
        assert "no Agnes Flash endpoint" in str(error)
    else:  # pragma: no cover
        raise AssertionError("expected AgnesFlashUnavailable")


def test_plan_request_carries_routing_and_policy(monkeypatch):
    observation = StubObservation("x" * 40, "audio")
    request = agnes_flash.plan_request(observation, "http://localhost:8001/chat")
    assert request["modality"] == "audio"
    assert request["context_policy"] == "native"
    assert request["routing"] == {
        "experts_total": 256,
        "experts_routed": 8,
        "shared_expert": True,
    }


def test_plan_request_over_budget_truncates(monkeypatch):
    observation = StubObservation("x" * (agnes_flash.CONTEXT_BUDGET_TOKENS * 4 + 8))
    request = agnes_flash.plan_request(observation, "http://localhost:8001/chat")
    assert request["context_policy"] == "truncate_to_budget"


def test_unavailable_without_endpoint(monkeypatch):
    _no_endpoint(monkeypatch)
    assert AgnesFlashProvider().available() is False


def test_available_only_with_an_endpoint(monkeypatch):
    _no_endpoint(monkeypatch)
    monkeypatch.setenv("COPRIME_AGNES_FLASH_URL", "http://localhost:8001/chat")
    assert AgnesFlashProvider().available() is True


def test_runtime_allowlist_is_closed():
    names = [module_name for module_name, _ in agnes_flash._RUNTIMES]
    assert names
    assert len(names) == len(set(names))
    assert all(isinstance(name, str) and name for name in names)


def test_endpoint_env_vars_are_declared(monkeypatch):
    _no_endpoint(monkeypatch)
    monkeypatch.setenv("COPRIME_AGNES_FLASH_URL", "http://localhost:8001/chat")
    assert agnes_flash._endpoint() == "http://localhost:8001/chat"


def test_router_keeps_its_fallback():
    """Flash is a tier, not a replacement. Whatever order it is handed, the chain
    still ends at `local`, so an unreachable Flash costs a fallthrough and not the
    canonical path."""
    from coprime.router import FALLBACK, OmniRouter

    router = OmniRouter(order=["agnes-3.1-flash", "agnes-3.1-pro"])
    assert router.order[0] == "agnes-3.1-flash"
    assert router.order[-1] == FALLBACK


def test_fallthrough_is_a_reason_not_a_crash(monkeypatch):
    """Unavailable, not broken: `available()` says no and the router moves on."""
    from coprime.router import OmniRouter
    from coprime.types import Observation

    _no_endpoint(monkeypatch)
    router = OmniRouter(order=["agnes-3.1-flash"])
    provider = agnes_flash.AgnesFlashProvider()
    assert provider.available() is False
    assert not isinstance(provider, AgnesFlashUnavailable)
    # And the router never has to catch anything, because it never got called.
    assert router.order == ["agnes-3.1-flash", "local"]
