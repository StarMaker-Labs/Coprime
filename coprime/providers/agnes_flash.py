"""Agnes-3.1-Flash as an omni provider: the cheap multimodal VLM tier.

https://huggingface.co/Agnes-AI/Agnes-3.1-Flash — multimodal sparse MoE VLM,
~42B LM params, ~4.4B active per token, 48 decoder layers, 256 routed experts
with top-8 routing plus one shared expert, BF16 weights in 37 safetensors
shards totalling 127.2 GB, served through the vendor's custom transformers /
vLLM plugin.

Agnes-3.1-Pro (#21) is the 1M-context reasoning tier. Flash is the tier we put
in front of it: same family, same request shape, an order of magnitude cheaper
per call, and it is the one that actually takes image/audio/video. The router
walks Flash first and falls through to Pro, then to `local`, like every other
provider here.

Three things this provider is deliberate about, because #22 and #5 both landed:

1. **A declared boundary.** Everything the provider can import, call or read is
   named at module scope: the flag, the runtime allowlist, the request budget,
   the modality table. No module name is taken from config, an env var, or a
   request body.
2. **Supervised calls.** One attempt, one deadline, both declared here and
   asserted against `ops/providers.toml`, so a wedged endpoint costs a
   fallthrough and not the router.
3. **Input sanitising.** Hidden Unicode tag blocks (U+E0000–U+E007F) in
   ingested corpora — the Wikipedia Bequest-motive case tokenized 1,134 visible
   characters into 2,616 tokens — are stripped on the way in and counted in
   telemetry instead of silently doubling someone's context bill.
"""
from __future__ import annotations

import importlib
import json
import os
import urllib.request

from coprime import telemetry
from coprime.flags import enabled
from coprime.providers.base import PROVIDERS, Provider
from coprime.types import Observation

FLAG = "agnes_flash"

# Model facts we route on, not facts we advertise. A test asserts against these.
LM_PARAMS_B = 42.0
ACTIVE_PARAMS_B = 4.4
DECODER_LAYERS = 48
EXPERTS_TOTAL = 256
EXPERTS_ROUTED = 8
SHARED_EXPERT = True
WEIGHTS_SHARDS = 37
WEIGHTS_GIB = 127.2
CONTEXT_BUDGET_TOKENS = 262_144
ROUGH_CHARS_PER_TOKEN = 4

OMNI_MODALITIES = frozenset({"image", "audio", "video", "speech", "text", "embedding"})

# Closed set. Importable by name, from this table, and nowhere else.
#
# No bare `vllm` entry: vLLM has no module-level `chat`, so importing it here
# would pull the whole serving stack in at request time and then fall through
# to the next entry anyway. Seconds of nothing. When the vendor plugin's real
# entry point is known it goes in this table by that name.
_RUNTIMES: tuple[tuple[str, str], ...] = (
    ("agnes_runtime", "chat"),
    ("transformers_plugin", "chat"),
)

# Supervision. One attempt, one deadline, one fact — and `ops/providers.toml`
# carries deadline_ms as the same number, with a test that fails if they drift.
# MAX_ATTEMPTS = 2 with a 1s backoff was 601s worst case on the router's clock
# for the tier whose whole reason for existing is being cheap. Same reasoning
# Firecrawl settled in #19.
REQUEST_TIMEOUT_S = 300
MAX_ATTEMPTS = 1
RETRY_BACKOFF_S = 1.0            # unreachable while MAX_ATTEMPTS == 1
DEADLINE_MS = REQUEST_TIMEOUT_S * 1000

# The Unicode Tags block (U+E0000–U+E007F): invisible, LLM-targeted, expensive.
# Not private use — that is planes 15 and 16 (U+E000–U+E0FF, U+F000–U+FFFF).
# The range was right; the word used to be wrong. A test pins both.
_TAG_BLOCK_FIRST = 0xE0000
_TAG_BLOCK_LAST = 0xE007F
_PRIVATE_USE_PLANES = ((0xE000, 0xE0FF), (0xF000, 0xFFFF))


class AgnesFlashUnavailable(RuntimeError):
    """No Agnes Flash endpoint or runtime could be found."""


def strip_tag_blocks(value: str) -> tuple[str, int]:
    """Remove Unicode Tags-block code points, returning (clean, removed_count).

    A document with 855 of them really did double its token count, so the count
    is emitted rather than swallowed.
    """
    if not value:
        return value, 0
    clean_chars = []
    removed = 0
    for char in value:
        code = ord(char)
        if _TAG_BLOCK_FIRST <= code <= _TAG_BLOCK_LAST:
            removed += 1
            continue
        clean_chars.append(char)
    clean = "".join(clean_chars)
    if removed:
        telemetry.event(
            "provider.agnes_flash.tagblock_stripped",
            removed=removed,
            visible=len(clean),
        )
    return clean, removed


def _endpoint() -> str | None:
    """Env first, so the playground and CI can point Flash somewhere cheap."""
    url = os.environ.get("COPRIME_AGNES_FLASH_URL")
    if url:
        return url
    weights = os.environ.get("COPRIME_AGNES_FLASH_WEIGHTS")
    if weights and os.path.exists(weights):
        return weights
    shards = os.environ.get("COPRIME_AGNES_FLASH_SHARDS_DIR")
    if shards and os.path.isdir(shards):
        return shards
    return None


def _token_estimate(observation: Observation) -> int:
    """Over-estimate on purpose. Routing down is cheap; a silent truncation from
    the serving stack is not."""
    return max(1, len(observation.value) // ROUGH_CHARS_PER_TOKEN)


def resolve_modality(observation: Observation) -> str:
    """Resolve the modality tag we send upstream, same contract as MiniCPM-o and
    Agnes-3.1-Pro. Anything unknown rides as text and is instrumented."""
    declared = None
    for attr in ("modality", "kind", "type"):
        value = getattr(observation, attr, None)
        if isinstance(value, str) and value:
            declared = value.lower()
            if declared in OMNI_MODALITIES:
                return declared
    telemetry.event(
        "provider.agnes_flash.modality_downgrade",
        **{"from": declared or "unknown"},
        to="text",
    )
    return "text"


def load_runner(endpoint: str):
    """Resolve a runtime from the declared allowlist only."""
    for module_name, entrypoint in _RUNTIMES:
        try:
            module = importlib.import_module(module_name)
        except Exception as error:  # pragma: no cover - runtime absent
            telemetry.event("provider.agnes_flash.no_runtime", module=module_name, error=repr(error))
            continue
        entry = getattr(module, entrypoint, None)
        if entry is not None:
            telemetry.event(
                "provider.agnes_flash.runtime_resolved",
                module=module_name,
                active_params_b=ACTIVE_PARAMS_B,
                experts=f"{EXPERTS_ROUTED}/{EXPERTS_TOTAL}",
            )
            return entry
    return None


def plan_request(observation: Observation, endpoint: str | None) -> dict:
    """Build the request body. Raises before a socket opens if nowhere to send it,
    so the router's fallthrough log carries a reason."""
    if endpoint is None:
        raise AgnesFlashUnavailable("no Agnes Flash endpoint, weights or runtime configured")

    clean, removed = strip_tag_blocks(observation.value)
    tokens = _token_estimate(observation)
    over_budget = tokens > CONTEXT_BUDGET_TOKENS
    if over_budget:
        telemetry.event(
            "provider.agnes_flash.context_downgrade",
            tokens=tokens,
            budget=CONTEXT_BUDGET_TOKENS,
        )

    return {
        "modality": resolve_modality(observation),
        "observation": clean,
        "tagblocks_removed": removed,
        "context_window": CONTEXT_BUDGET_TOKENS,
        "context_policy": "truncate_to_budget" if over_budget else "native",
        "routing": {
            "experts_total": EXPERTS_TOTAL,
            "experts_routed": EXPERTS_ROUTED,
            "shared_expert": SHARED_EXPERT,
        },
    }


@PROVIDERS.register("agnes-3.1-flash")
class AgnesFlashProvider(Provider):
    name = "agnes-3.1-flash"

    def available(self) -> bool:
        if not enabled(FLAG):
            return False
        return _endpoint() is not None

    def infer(self, observation: Observation) -> str:
        endpoint = _endpoint()
        request = plan_request(observation, endpoint)
        with telemetry.span("provider.agnes_flash.infer", modality=request["modality"]):
            if endpoint.startswith("http"):
                return self._call_http(endpoint, request)
            return self._call_local(endpoint, request)

    def _call_http(self, endpoint: str, request: dict) -> str:
        """One attempt, bounded by REQUEST_TIMEOUT_S, which is the same number
        ops/providers.toml carries as deadline_ms. A failure is a fallthrough,
        not a retry: a wedged endpoint should cost the router one deadline."""
        payload = json.dumps(request).encode("utf-8")
        for attempt in range(1, MAX_ATTEMPTS + 1):
            req = urllib.request.Request(
                endpoint,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as response:
                    body = json.loads(response.read().decode("utf-8"))
                self._record_routing(body)
                return str(body.get("text", body)) if isinstance(body, dict) else str(body)
            except Exception as error:
                telemetry.event(
                    "provider.agnes_flash.attempt_failed",
                    attempt=attempt,
                    max_attempts=MAX_ATTEMPTS,
                    deadline_ms=DEADLINE_MS,
                    error=repr(error),
                )
        raise AgnesFlashUnavailable(
            f"flash call failed after {MAX_ATTEMPTS} attempt(s), deadline {DEADLINE_MS}ms"
        )

    def _call_local(self, endpoint: str, request: dict) -> str:
        """In-process weights. Resolved lazily so importing the provider is free —
        127.2 GB of safetensors must not be an import-time cost for anyone."""
        runner = load_runner(endpoint)
        if runner is None:
            raise AgnesFlashUnavailable(f"no runtime for {endpoint!r}")
        result = runner(request)
        return result if isinstance(result, str) else str(result)

    def _record_routing(self, body) -> None:
        """Whatever the serving stack reports about expert load, if anything."""
        routing = body.get("routing") if isinstance(body, dict) else None
        if not isinstance(routing, dict):
            return
        telemetry.event(
            "provider.agnes_flash.expert_load",
            routed=routing.get("routed", EXPERTS_ROUTED),
            total=routing.get("total", EXPERTS_TOTAL),
            active_params_b=routing.get("active_params_b", ACTIVE_PARAMS_B),
        )
