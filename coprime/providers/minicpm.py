"""MiniCPM-o 5.5 as an omni provider: vision, streaming audio/video, speech, tools.

https://github.com/OpenBMB/MiniCPM-o — 35B-A3B MoE, full-duplex multimodal.

Registered with the omni router like every other provider. Nothing here is on the
core path: if the endpoint is unreachable the router falls through to `local` and
the canonical output is unchanged.
"""
from __future__ import annotations

import os

from coprime import telemetry
from coprime.flags import enabled
from coprime.providers.base import PROVIDERS, Provider
from coprime.types import Observation

FLAG = "minicpm_omni"

# Modality tags we know how to hand to MiniCPM-o. Everything else rides as text,
# and the downgrade is instrumented rather than silent.
OMNI_MODALITIES = frozenset({"image", "audio", "video", "speech", "text"})


class MiniCPMUnavailable(RuntimeError):
    """No MiniCPM-o endpoint or local weights could be found."""


def _endpoint() -> str | None:
    """Where the model lives. Env first, so the playground and CI can override."""
    url = os.environ.get("COPRIME_MINICPM_URL")
    if url:
        return url
    weights = os.environ.get("COPRIME_MINICPM_WEIGHTS")
    if weights and os.path.exists(weights):
        return weights
    return None


@PROVIDERS.register("minicpm-o")
class MiniCPMProvider(Provider):
    name = "minicpm-o"

    def _modality(self, observation: Observation) -> str:
        """Resolve the modality tag we send upstream.

        Anything outside `OMNI_MODALITIES` is sent as text, and every such send
        emits `provider.minicpm.modality_downgrade` with the tag it came from.
        The count is a controlled variable (see #9): it is the difference
        between "the model disagreed" and "the model was never told what it was
        looking at".
        """
        declared = None
        for attr in ("modality", "kind", "type"):
            value = getattr(observation, attr, None)
            if isinstance(value, str) and value:
                declared = value.lower()
                if declared in OMNI_MODALITIES:
                    return declared
        telemetry.event(
            "provider.minicpm.modality_downgrade",
            **{"from": declared or "unknown"},
            to="text",
        )
        return "text"

    def available(self) -> bool:
        if not enabled(FLAG):
            return False
        return _endpoint() is not None

    def infer(self, observation: Observation) -> str:
        endpoint = _endpoint()
        if endpoint is None:
            raise MiniCPMUnavailable("no MiniCPM-o endpoint or weights configured")

        request = {
            "modality": self._modality(observation),
            "full_duplex": True,
            "tools": True,
            "observation": observation.value,
        }

        with telemetry.span("provider.minicpm.infer", modality=request["modality"]):
            return self._call(endpoint, request, observation)

    def _call(self, endpoint: str, request: dict, observation: Observation) -> str:
        """Talk to the model. Local weights first, HTTP otherwise.

        Any failure propagates to the router, which logs `router.fallthrough`
        and keeps walking down the chain. That is the whole point of the router.
        """
        if endpoint.startswith("http"):
            return self._call_http(endpoint, request)
        return self._call_local(endpoint, request, observation)

    def _call_http(self, endpoint: str, request: dict) -> str:
        import json
        import urllib.request

        payload = json.dumps(request).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as response:
            body = json.loads(response.read().decode("utf-8"))
        return str(body.get("text", body))

    def _call_local(self, endpoint: str, request: dict, observation: Observation) -> str:
        """In-process weights. Loaded lazily so importing the provider is free."""
        runner = _load_runner(endpoint)
        if runner is None:
            raise MiniCPMUnavailable(f"no runtime for {endpoint!r}")
        result = runner(request)
        if isinstance(result, str):
            return result
        return str(result)


def _load_runner(endpoint: str):
    """Best-effort import of whatever runtime is installed for the weights."""
    try:
        from minicpm_o import chat  # type: ignore
    except Exception as error:  # pragma: no cover - runtime absent
        telemetry.event("provider.minicpm.no_runtime", error=repr(error))
        return None
    return chat
