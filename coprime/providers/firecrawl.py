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

Flag: `omni_firecrawl`, default on. A missing key, a missing endpoint, a rate limit
or a 500 is a fallthrough, not an error. 🤝

Environment. Exactly two things are read from the process, and each has exactly
one reader:

    FIRECRAWL_API_KEY / COPRIME_FIRECRAWL_KEY   -> _api_key()
    COPRIME_FIRECRAWL_ENDPOINT                  -> _endpoint()

There is no other endpoint variable. An earlier revision had a second one
(`FIRECRAWL_API_KEY_ENDPOINT`) that nothing set and nothing documented, which is
worse than dead code: it looks like the key variable, and a key set in the wrong
place is the kind of thing that gets copy-pasted into a deploy manifest, at which
point an API key is sent as a hostname. One place a URL can come from.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from coprime import telemetry
from coprime.flags import enabled
from coprime.providers.base import PROVIDERS, Provider
from coprime.types import Observation

FLAG = "omni_firecrawl"
DEFAULT_ENDPOINT = "https://api.firecrawl.dev/v1"
TIMEOUT_SECONDS = 20.0
MAX_CHARS = 8_000  # keep the scrape inside the reason stage's budget

# Places a URL actually lives on a perception payload.
_URL_KEYS = ("reference", "url", "uri", "href", "source_url", "link")
# Places a human-readable reference actually lives, when there is nothing to scrape.
_REFERENCE_KEYS = ("reference", "title", "text", "question")


class FirecrawlUnavailable(RuntimeError):
    """No key, no endpoint, no network. Always a fallthrough."""


def _flag_enabled() -> bool:
    """`omni_firecrawl`, defaulting to on.

    Same convention as the MiniCPM flag: absent from flags.toml means on, and the
    flag is a plain top-level key (a dotted `[omni] firecrawl` table would not be
    found by a literal lookup — that was the first revision's bug).
    """
    return bool(enabled(FLAG, default=True))


def _endpoint() -> str:
    """Base URL for the Firecrawl API. One variable, one reader.

    `COPRIME_FIRECRAWL_ENDPOINT` for a self-hosted deployment, the hosted
    endpoint otherwise. Nothing else is consulted.
    """
    url = os.environ.get("COPRIME_FIRECRAWL_ENDPOINT")
    return url or DEFAULT_ENDPOINT


def _api_key() -> str | None:
    """The key, and the only place a key is read from the process."""
    return os.environ.get("FIRECRAWL_API_KEY") or os.environ.get("COPRIME_FIRECRAWL_KEY")


def _url_from(source: Any) -> str | None:
    """A URL if `source` (a string or a payload dict) carries one, else None."""
    if isinstance(source, str):
        return source if source.startswith(("http://", "https://")) else None
    if isinstance(source, dict):
        for key in _URL_KEYS:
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

    # -- observation handling -------------------------------------------------

    def _target(self, observation: Observation) -> str | None:
        """Pull a URL out of an observation.

        Observations arrive as `Observation(value=...)`: the grounded payload lives
        in `value` and may be a perception dict carrying a `url`/`reference`, or a
        bare string that is itself a URL. Check the reference, the payload, then
        the observation itself, and stop.
        """
        for source in (
            getattr(observation, "reference", None),
            getattr(observation, "value", None),
            observation,
        ):
            url = _url_from(source)
            if url is not None:
                return url
        return None

    def _reference(self, observation: Observation) -> str:
        """The observation handed back untouched, as a string."""
        value = getattr(observation, "value", observation)
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            for key in _REFERENCE_KEYS:
                candidate = value.get(key)
                if isinstance(candidate, str) and candidate.strip():
                    return candidate.strip()
        return str(value)

    # -- inference ------------------------------------------------------------

    def infer(self, observation: Observation) -> str:
        target = self._target(observation)
        if target is None:
            # Nothing to scrape. Not an error: the observation simply has no web
            # reference, so we hand it back untouched for the next provider.
            telemetry.event("provider.firecrawl.no_target", provider=self.name)
            return self._reference(observation)

        telemetry.event("provider.firecrawl.scrape", provider=self.name, target=target)
        payload = self._scrape(target)
        markdown = self._markdown(payload)
        if not markdown:
            telemetry.event("provider.firecrawl.empty", provider=self.name, target=target)
            return target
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
