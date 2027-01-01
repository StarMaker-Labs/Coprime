"""Firecrawl: the web as a modality. 🚀

https://github.com/firecrawl/firecrawl — "the knowledge infrastructure to make your
agents smarter." It connects an agent to the web, and to Alexandria, their library
everything else.

This module makes the web a first-class observation source for the omni router.
Firecrawl is a *knowledge* provider, not a reasoning provider: it does not compete
with `local` for the canonical answer, it supplies context the reason stage can
consume. That is why it is not in the canonical path and why its failure is never
interesting — `available()` returns false, the router falls through, and the
reference output comes out the same.

Add to pipeline.toml (ahead of "local") only when you want it in the chain:

    providers = ["firecrawl", "minicpm-o", "local"]

Flag: `omni.firecrawl`, default on. A missing key, a missing endpoint, a rate limit
or a 500 is a fallthrough, not an error. 🤝
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from coprime import telemetry
from coprime.flags import enabled  # absent -> default on; see _flag_enabled below
from coprime.providers.base import PROVIDERS, Provider
from coprime.types import Observation

DEFAULT_ENDPOINT = "https://api.firecrawl.dev/v1"
TIMEOUT_SECONDS = 20.0
MAX_CHARS = 8_000  # keep the scrape inside the reason stage's budget


class FirecrawlUnavailable(RuntimeError):
    """No key, no endpoint, no network. Always a fallthrough."""


def _flag_enabled() -> bool:
    """`omni.firecrawl`, defaulting to on.

    `coprime.flags` may not carry the key yet (this PR does not touch flags.toml),
    so a missing flag is treated as on and reported through telemetry rather than
    silently defaulting. Same shape as the MiniCPM flag.
    """
    try:
        return bool(enabled("omni.firecrawl", default=True))
    except TypeError:
        # flags.enabled does not take a default in this build
        try:
            return bool(enabled("omni.firecrawl"))
        except (KeyError, TypeError, ValueError):
            telemetry.event("provider.flag.missing", provider="firecrawl", flag="omni.firecrawl")
            return True
    except (KeyError, ValueError):
        telemetry.event("provider.flag.missing", provider="firecrawl", flag="omni.firecrawl")
        return True


def _endpoint() -> str:
    return os.environ.get("COPRIME_FIRECRAWL_ENDPOINT") or os.environ.get(
        "FIRECRAWL_API_KEY_ENDPOINT"
    ) or DEFAULT_ENDPOINT


def _api_key() -> str | None:
    return os.environ.get("FIRECRAWL_API_KEY") or os.environ.get("COPRIME_FIRECRAWL_KEY")


def _target(observation: Observation) -> str | None:
    """Pull a URL out of an observation.

    Firecrawl wants a URL. Observations are dicts, strings or objects with a
    `reference`, so we look in the places a URL actually lives and stop.
    """
    for source in (
        getattr(observation, "reference", None),
        observation,
    ):
        if isinstance(source, str):
            if source.startswith(("http://", "https://")):
                return source
            continue
        if isinstance(source, dict):
            for key in ("url", "uri", "href", "source_url", "link"):
                value = source.get(key)
                if isinstance(value, str) and value.startswith(("http://", "https://")):
                    return value
    return None


@PROVIDERS.register("firecrawl")
class FirecrawlProvider(Provider):
    """Scrapes the observation's reference into text the platform can reason over."""

    name = "firecrawl"
    capabilities = frozenset({"web", "text"})

    # -- availability -------------------------------------------------------

    def available(self) -> bool:
        if not _flag_enabled():
            return False
        return _api_key() is not None

    # -- inference ----------------------------------------------------------

    def infer(self, observation: Observation) -> str:
        target = _target(observation)
        if target is None:
            # Nothing to scrape. Not an error: the observation simply has no web
            # reference, so we hand it back untouched for the next provider.
            telemetry.event("provider.firecrawl.no_target", provider=self.name)
            return str(getattr(observation, "reference", observation))

        telemetry.event("provider.firecrawl.scrape", provider=self.name, target=target)
        payload = self._scrape(target)
        markdown = self._markdown(payload)
        if not markdown:
            telemetry.event("provider.firecrawl.empty", provider=self.name, target=target)
            return str(target)
        return markdown[:MAX_CHARS]

    # -- transport ----------------------------------------------------------

    def _scrape(self, target: str) -> dict[str, Any]:
        key = _api_key()
        if key is None:
            raise FirecrawlUnavailable("no FIRECRAWL_API_KEY at scrape time")

        request = urllib.request.Request(
            f"{_endpoint().rstrip('/')}/scrape",
            data=json.dumps({"url": target, "formats": ["markdown"]}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "coprime-omni/3.0 (+firecrawl provider)",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as error:
            raise FirecrawlUnavailable(repr(error)) from error
        except json.JSONDecodeError as error:
            raise FirecrawlUnavailable(f"non-json body from firecrawl: {error}") from error

    @staticmethod
    def _markdown(payload: dict[str, Any]) -> str:
        """Firecrawl nests the document under `data` (v1) or `data.markdown` (v2)."""
        if not isinstance(payload, dict):
            return ""
        data = payload.get("data", payload)
        if isinstance(data, list):
            data = data[0] if data else {}
        if not isinstance(data, dict):
            return ""
        for key in ("markdown", "text", "rawHtml", "content"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""


__all__ = ["FirecrawlProvider", "FirecrawlUnavailable"]
