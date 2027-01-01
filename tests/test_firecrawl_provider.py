"""Firecrawl provider tests. 🚀

Availability, flag behaviour, endpoint resolution, target extraction, fallthrough.
No network: the transport is exercised against a stubbed `urlopen`.
"""
from __future__ import annotations

import io
import json
import urllib.error

import pytest

from coprime import telemetry
from coprime.providers import PROVIDERS
from coprime.providers.firecrawl import (
    DEFAULT_ENDPOINT,
    MAX_CHARS,
    FirecrawlProvider,
    FirecrawlUnavailable,
)
from coprime.router import NoRoute, OmniRouter
from coprime.types import Observation


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test-key")
    monkeypatch.delenv("COPRIME_FIRECRAWL_ENDPOINT", raising=False)
    monkeypatch.delenv("COPRIME_FIRECRAWL_KEY", raising=False)


class TestRegistration:
    def test_registered_under_its_name(self):
        assert "firecrawl" in PROVIDERS.names()

    def test_resolves(self):
        assert isinstance(PROVIDERS.resolve("firecrawl")(), FirecrawlProvider)

    def test_capabilities_include_web(self):
        assert {"web", "text"} <= FirecrawlProvider.capabilities


class TestAvailability:
    def test_available_with_a_key(self):
        assert FirecrawlProvider().available() is True

    def test_unavailable_without_a_key(self, monkeypatch):
        monkeypatch.delenv("FIRECRAWL_API_KEY")
        monkeypatch.delenv("COPRIME_FIRECRAWL_KEY", raising=False)
        assert FirecrawlProvider().available() is False

    def test_lab_prefixed_key_counts(self, monkeypatch):
        monkeypatch.delenv("FIRECRAWL_API_KEY")
        monkeypatch.setenv("COPRIME_FIRECRAWL_KEY", "fc-lab-key")
        assert FirecrawlProvider().available() is True

    def test_flag_off_short_circuits(self, monkeypatch):
        monkeypatch.setattr(
            "coprime.providers.firecrawl._flag_enabled", lambda: False
        )
        assert FirecrawlProvider().available() is False


class TestEndpoint:
    """One variable can set the endpoint. Nothing else can. 🔒

    A revision of this provider read a second variable for the endpoint that
    nothing set and nothing documented. It looked like the key variable, so
    somebody would eventually set it to a key and we would send an API key as a
    hostname. These tests exist so that does not come back.
    """

    def test_default_when_unset(self):
        from coprime.providers import firecrawl

        assert firecrawl._endpoint() == DEFAULT_ENDPOINT

    def test_lab_variable_is_honoured(self, monkeypatch):
        monkeypatch.setenv(
            "COPRIME_FIRECRAWL_ENDPOINT", "http://firecrawl.internal:3002/v1"
        )
        from coprime.providers import firecrawl

        assert firecrawl._endpoint() == "http://firecrawl.internal:3002/v1"

    def test_a_key_is_never_an_endpoint(self, monkeypatch):
        """The failure mode: a key set in the endpoint's position.

        With neither endpoint variable set the hosted endpoint comes back even
        when the key variable holds something URL-shaped.
        """
        monkeypatch.setenv("FIRECRAWL_API_KEY", "https://api.firecrawl.dev/v1")
        from coprime.providers import firecrawl

        assert firecrawl._endpoint() == DEFAULT_ENDPOINT
        assert firecrawl._api_key() == "https://api.firecrawl.dev/v1"


class TestTargetExtraction:
    @pytest.mark.parametrize(
        "observation,expected",
        [
            ({"url": "https://a.test"}, "https://a.test"),
            ({"uri": "https://b.test"}, "https://b.test"),
            ({"link": "https://c.test"}, "https://c.test"),
            ({"reference": "https://d.test"}, "https://d.test"),
            ({"url": "not-a-url"}, None),
            ({"title": "no url here"}, None),
        ],
    )
    def test_target(self, observation, expected):
        assert FirecrawlProvider()._target(Observation(observation)) == expected


class TestInfer:
    def test_no_target_is_handed_back_untouched(self, monkeypatch):
        def boom(*args, **kwargs):  # pragma: no cover - must not be reached
            raise AssertionError("scraped with no target")

        monkeypatch.setattr(urllib.request, "urlopen", boom)
        provider = FirecrawlProvider()
        assert provider.infer(Observation({"title": "no url"})) == "no url"

    def test_scrape_returns_markdown(self, monkeypatch):
        body = json.dumps({"data": {"markdown": "# Firecrawl\n\nhello"}}).encode()
        monkeypatch.setattr(
            urllib.request,
            "urlopen",
            lambda request, timeout: _response(body),
        )
        result = FirecrawlProvider().infer(Observation({"url": "https://a.test"}))
        assert result.startswith("# Firecrawl")

    def test_truncated_to_budget(self, monkeypatch):
        body = json.dumps({"data": {"markdown": "x" * (MAX_CHARS * 3)}}).encode()
        monkeypatch.setattr(
            urllib.request,
            "urlopen",
            lambda request, timeout: _response(body),
        )
        result = FirecrawlProvider().infer(Observation({"url": "https://a.test"}))
        assert len(result) == MAX_CHARS

    def test_empty_document_falls_back_to_the_target(self, monkeypatch):
        body = json.dumps({"data": {"markdown": "   "}}).encode()
        monkeypatch.setattr(
            urllib.request,
            "urlopen",
            lambda request, timeout: _response(body),
        )
        assert FirecrawlProvider().infer(Observation({"url": "https://a.test"})) == (
            "https://a.test"
        )


class TestTransportFailure:
    def test_http_error_is_unavailable(self, monkeypatch):
        def raise_http(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 500, "boom", {}, None)

        monkeypatch.setattr(urllib.request, "urlopen", raise_http)
        with pytest.raises(FirecrawlUnavailable):
            FirecrawlProvider()._scrape("https://a.test")

    def test_missing_key_at_scrape_time(self, monkeypatch):
        monkeypatch.delenv("FIRECRAWL_API_KEY")
        monkeypatch.delenv("COPRIME_FIRECRAWL_KEY", raising=False)
        with pytest.raises(FirecrawlUnavailable):
            FirecrawlProvider()._scrape("https://a.test")

    def test_timeout_is_unavailable(self, monkeypatch):
        def raise_timeout(request, timeout):
            raise TimeoutError("scrape hung")

        monkeypatch.setattr(urllib.request, "urlopen", raise_timeout)
        with pytest.raises(FirecrawlUnavailable):
            FirecrawlProvider()._scrape("https://a.test")


class TestRouterFallthrough:
    """A dead Firecrawl must never change the canonical answer. 🤝"""

    def test_unavailable_provider_is_skipped(self, monkeypatch):
        monkeypatch.delenv("FIRECRAWL_API_KEY")
        monkeypatch.delenv("COPRIME_FIRECRAWL_KEY", raising=False)
        router = OmniRouter(order=["firecrawl", "local"])
        assert "local" in router.order
        # No key: firecrawl is skipped at route time and local answers. 42 is
        # divisible by 3, so the reference answer is "Fizz".
        assert router.route(Observation(42)) == "Fizz"

    def test_raising_provider_records_fallthrough(self, monkeypatch):
        def raise_http(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 500, "boom", {}, None)

        monkeypatch.setattr(urllib.request, "urlopen", raise_http)
        events: list[tuple] = []
        monkeypatch.setattr(
            telemetry, "event", lambda name, **kw: events.append((name, kw))
        )
        router = OmniRouter(order=["firecrawl", "local"])
        # The chain falls through firecrawl (500) to local, and local realizes
        # quantities — a URL payload is not a quantity, so the chain ends in
        # NoRoute. What we assert is the firecrawl -> local fallthrough itself.
        try:
            router.route(Observation({"url": "https://a.test"}))
        except NoRoute:
            pass
        assert any(name == "router.fallthrough" for name, _ in events)


def _response(body: bytes):
    return _StubResponse(io.BytesIO(body))


class _StubResponse:
    def __init__(self, buffer):
        self._buffer = buffer

    def read(self):
        return self._buffer.read()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False
