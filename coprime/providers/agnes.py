"""Agnes-3.1-Pro as an omni provider: multimodal MoE, 1M context via YaRN.

https://huggingface.co/Agnes-AI/Agnes-3.1-Pro — ~147B LM params, ~8.3B active per
token, 512 routed experts with top-10 routing, hybrid linear/sparse attention,
1M configured context, BF16 weights.

Registered with the omni router like every other provider. Nothing here is on the
core path: no endpoint, no flag, unreachable host — the router logs
`router.fallthrough`, keeps walking, and `local` answers. The canonical output is
the same either way.
"""
from __future__ import annotations

import importlib
import os

from coprime import telemetry
from coprime.flags import enabled
from coprime.providers.base import PROVIDERS, Provider
from coprime.types import Observation

FLAG = "agnes_moe"

# Declared runtimes for the in-process path. A closed set, imported by name from
# this table and nowhere else: no module name comes from config, an env var, or a
# request body. See #22 — Flash ships the same table, and this one matches it.

# Modality tags we know how to hand to Agnes. Everything else rides as text, and
# the downgrade is instrumented rather than silent.
OMNI_MODALITIES = frozenset({"image", "audio", "video", "speech", "text", "embedding"})

# Model facts we route on, not facts we advertise. Kept as module constants so a
# test can assert against them and the doc page can quote them.
EXPERTS_TOTAL = 512
EXPERTS_ROUTED = 10
ACTIVE_PARAMS_B = 8.3
CONTEXT_BUDGET_TOKENS = 1_000_000
ROUGH_CHARS_PER_TOKEN = 4

_RUNTIMES: tuple[tuple[str, str], ...] = (
    ("agnes_runtime", "chat"),
    ("agnes", "chat"),
)


class AgnesUnavailable(RuntimeError):
    """No Agnes endpoint or local weights could be found."""


def _endpoint() -> str | None:
    """Where the model lives. Env first, so the playground and CI can override."""
    url = os.environ.get("COPRIME_AGNES_URL")
    if url:
        return url
    weights = os.environ.get("COPRIME_AGNES_WEIGHTS")
    if weights and os.path.exists(weights):
        return weights
    shards = os.environ.get("COPRIME_AGNES_SHARDS_DIR")
    if shards and os.path.isdir(shards):
        return shards
    return None


def _token_estimate(observation: Observation) -> int:
    """Rough token count. We would rather over-estimate and route down than blow
    the ceiling and get a silent truncation from the serving stack."""
    return max(1, len(observation.value) // ROUGH_CHARS_PER_TOKEN)


def resolve_modality(observation: Observation) -> str:
    """Resolve the modality tag we send upstream.

    Anything outside `OMNI_MODALITIES` is sent as text, and every such send emits
    `provider.agnes.modality_downgrade` with the tag it came from. Same contract
    as the MiniCPM-o provider, factored into a pure function so it can be tested
    without an instance.
    """
    declared = None
    for attr in ("modality", "kind", "type"):
        value = getattr(observation, attr, None)
        if isinstance(value, str) and value:
            declared = value.lower()
            if declared in OMNI_MODALITIES:
                return declared
    telemetry.event(
        "provider.agnes.modality_downgrade",
        **{"from": declared or "unknown"},
        to="text",
    )
    return "text"


def plan_request(observation: Observation, endpoint: str | None) -> dict:
    """Build the request body. Raises before we open a socket if we have nowhere
    to send it, so the router's fallthrough log has a reason attached."""
    if endpoint is None:
        raise AgnesUnavailable("no Agnes endpoint or weights configured")

    tokens = _token_estimate(observation)
    over_budget = tokens > CONTEXT_BUDGET_TOKENS
    if over_budget:
        telemetry.event(
            "provider.agnes.context_downgrade",
            tokens=tokens,
            budget=CONTEXT_BUDGET_TOKENS,
        )

    request = {
        "modality": resolve_modality(observation),
        "context_window": CONTEXT_BUDGET_TOKENS,
        "context_policy": "yarn_pass_through" if over_budget else "native",
        "experts": {"total": EXPERTS_TOTAL, "routed": EXPERTS_ROUTED},
        "observation": observation.value,
    }
    return request


@PROVIDERS.register("agnes-3.1-pro")
class AgnesProvider(Provider):
    name = "agnes-3.1-pro"

    def available(self) -> bool:
        if not enabled(FLAG):
            return False
        return _endpoint() is not None

    def infer(self, observation: Observation) -> str:
        endpoint = _endpoint()
        request = plan_request(observation, endpoint)
        with telemetry.span("provider.agnes.infer", modality=request["modality"]):
            return self._call(endpoint, request, observation)

    def _call(self, endpoint: str, request: dict, observation: Observation) -> str:
        """Talk to the model. Shards dir / weights first, HTTP otherwise.

        Any failure propagates to the router, which logs `router.fallthrough` and
        keeps walking down the chain. That is the whole point of the router.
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
        with urllib.request.urlopen(req, timeout=300) as response:
            body = json.loads(response.read().decode("utf-8"))

        routing = body.get("routing") if isinstance(body, dict) else None
        if isinstance(routing, dict):
            telemetry.event(
                "provider.agnes.expert_load",
                routed=routing.get("routed", EXPERTS_ROUTED),
                total=routing.get("total", EXPERTS_TOTAL),
                active_params_b=routing.get("active_params_b", ACTIVE_PARAMS_B),
            )
        return str(body.get("text", body)) if isinstance(body, dict) else str(body)

    def _call_local(self, endpoint: str, request: dict, observation: Observation) -> str:
        """In-process weights. Loaded lazily so importing the provider is free —
        396 GB of safetensors must not be an import-time cost for anyone."""
        runner = _load_runner(endpoint)
        if runner is None:
            raise AgnesUnavailable(f"no runtime for {endpoint!r}")
        result = runner(request)
        if isinstance(result, str):
            return result
        return str(result)


def _load_runner(endpoint: str):
    """Resolve the in-process runtime from the declared table, not from whatever
    happens to be importable under a name we guessed."""
    for module_name, entrypoint in _RUNTIMES:
        try:
            module = importlib.import_module(module_name)
        except Exception as error:  # pragma: no cover - runtime absent
            telemetry.event("provider.agnes.no_runtime", module=module_name, error=repr(error))
            continue
        entry = getattr(module, entrypoint, None)
        if entry is not None:
            telemetry.event(
                "provider.agnes.runtime_resolved",
                module=module_name,
                active_params_b=ACTIVE_PARAMS_B,
                experts=f"{EXPERTS_ROUTED}/{EXPERTS_TOTAL}",
            )
            return entry
    return None
