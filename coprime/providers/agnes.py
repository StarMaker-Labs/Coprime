"""Agnes-3.1-Pro as an omni provider: multimodal MoE, 1M context via YaRN.

https://huggingface.co/Agnes-AI/Agnes-3.1-Pro — ~147B LM params, ~8.3B active per
token, 512 routed experts with top-10 routing, hybrid linear/sparse attention,
1M configured context, BF16 weights.

Registered with the omni router like every other provider. Nothing here is on the
core path: no endpoint, no flag, unreachable host — the router logs
`router.fallthrough`, keeps walking, and `local` answers. The canonical output is
the same either way.

Four things this provider is deliberate about, because #22, #5 and Yvan's pass over
#28 all landed:

1. **A declared boundary.** The flag, the runtime allowlist, the supervision
   constants, the modality table and the tag-block range are all named at module
   scope. No module name comes from config, an env var, or a request body.
2. **The Flash treatment.** Flash got one attempt and one deadline in #23; Pro is
   the tier it falls through *to*, so the same discipline here costs the router one
   deadline and not a wedged socket. Declared below, asserted against
   `ops/providers.toml` by tests/test_agnes_pro_family.py.
3. **Input sanitising.** Hidden Unicode tag blocks (U+E0000–U+E007F) are stripped
   on the way in and the count is emitted, the same habit Flash has. Pro is
   downstream of Flash in the chain but not upstream of anything, so an ingested
   corpus that reached it directly used to be billed at double the tokens for
   characters nobody can see.
4. **Strip before you measure.** The budget decision is taken on the clean length,
   not the raw one, so a payload with 855 invisible code points is not routed down
   a tier on the strength of characters it is about to lose.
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

FLAG = "agnes_moe"

# Modality tags we know how to hand to Agnes. Everything else rides as text, and
# the downgrade is instrumented rather than silent. Same table Flash and MiniCPM-o
# ship.
OMNI_MODALITIES = frozenset({"image", "audio", "video", "speech", "text", "embedding"})

# Model facts we route on, not facts we advertise. Kept as module constants so a
# test can assert against them and the doc page can quote them.
EXPERTS_TOTAL = 512
EXPERTS_ROUTED = 10
ACTIVE_PARAMS_B = 8.3
CONTEXT_BUDGET_TOKENS = 1_000_000
ROUGH_CHARS_PER_TOKEN = 4

# The closed runtime allowlist. Importable by name, from this table, and nowhere
# else — that is the whole content of the declaration. Same table as Flash, in the
# same order, and asserted equal in both directions by
# tests/test_agnes_pro_family.py::test_the_two_runtime_tables_are_the_same_table.
#
# No bare `vllm` entry: vLLM has no module-level `chat`, so importing it here would
# pull the whole serving stack in at request time and then fall through to the next
# entry anyway. The guessy `("agnes", "chat")` pair this table used to carry was
# never a vendor plugin name; it was a placeholder that happened to import. It is
# gone, and `transformers_plugin` is what the vendor actually ships. When the real
# Pro entry point is known it goes in this table by that name, in both tiers.
_RUNTIMES: tuple[tuple[str, str], ...] = (
    ("agnes_runtime", "chat"),
    ("transformers_plugin", "chat"),
)

# Supervision. One attempt, one deadline, one fact — and `ops/providers.toml`
# carries deadline_ms as the same number, with a test that fails if they drift.
# The 300 used to live in exactly one place, as a bare literal on the urlopen
# call, and the table admitted it in a comment saying "for now." It is not a
# comment any more.
REQUEST_TIMEOUT_S = 300
MAX_ATTEMPTS = 1
RETRY_BACKOFF_S = 1.0            # unreachable while MAX_ATTEMPTS == 1
DEADLINE_MS = REQUEST_TIMEOUT_S * 1000

# The Unicode Tags block (U+E0000–U+E007F): invisible, LLM-targeted, expensive.
# Not private use — that is planes 15 and 16 (U+E000–U+E0FF, U+F000–U+FFFF).
# Same range Flash declares, asserted equal to Flash's by the family test.
_TAG_BLOCK_FIRST = 0xE0000
_TAG_BLOCK_LAST = 0xE007F
_PRIVATE_USE_PLANES = ((0xE000, 0xE0FF), (0xF000, 0xFFFF))


class AgnesUnavailable(RuntimeError):
    """No Agnes endpoint or local weights could be found."""


def strip_tag_blocks(value: str) -> tuple[str, int]:
    """Remove Unicode Tags-block code points, returning (clean, removed_count).

    Same contract as Flash's: a document with 855 of them really did double its
    token count, so the count is emitted rather than swallowed.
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
            "provider.agnes.tagblock_stripped",
            removed=removed,
            visible=len(clean),
        )
    return clean, removed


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


def _token_estimate(text: str) -> int:
    """Rough token count on an already-clean string. Takes a string, not an
    Observation, so the call site cannot accidentally hand it the dirty one."""
    return max(1, len(text) // ROUGH_CHARS_PER_TOKEN)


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
    to send it, so the router's fallthrough log has a reason attached.

    Order matters: strip, then estimate. The budget check reads the clean length.
    """
    if endpoint is None:
        raise AgnesUnavailable("no Agnes endpoint or weights configured")

    clean, removed = strip_tag_blocks(observation.value)
    tokens = _token_estimate(clean)
    over_budget = tokens > CONTEXT_BUDGET_TOKENS
    if over_budget:
        telemetry.event(
            "provider.agnes.context_downgrade",
            tokens=tokens,
            budget=CONTEXT_BUDGET_TOKENS,
        )

    return {
        "modality": resolve_modality(observation),
        "context_window": CONTEXT_BUDGET_TOKENS,
        "context_policy": "yarn_pass_through" if over_budget else "native",
        "experts": {"total": EXPERTS_TOTAL, "routed": EXPERTS_ROUTED},
        "observation": clean,
        "tagblocks_removed": removed,
    }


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
        """One attempt, bounded by REQUEST_TIMEOUT_S, which is the same number
        `ops/providers.toml` carries as deadline_ms. A failure is a fallthrough,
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
                    "provider.agnes.attempt_failed",
                    attempt=attempt,
                    max_attempts=MAX_ATTEMPTS,
                    deadline_ms=DEADLINE_MS,
                    error=repr(error),
                )
        raise AgnesUnavailable(
            f"pro call failed after {MAX_ATTEMPTS} attempt(s), deadline {DEADLINE_MS}ms"
        )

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

    def _record_routing(self, body) -> None:
        """Whatever the serving stack reports about expert load, if anything.

        Discrete top-10 expert selection is the sharpest boundary this tier has, so
        it is recorded rather than dropped on the floor (arXiv 2612.50417, from the
        research side).
        """
        routing = body.get("routing") if isinstance(body, dict) else None
        if not isinstance(routing, dict):
            return
        telemetry.event(
            "provider.agnes.expert_load",
            routed=routing.get("routed", EXPERTS_ROUTED),
            total=routing.get("total", EXPERTS_TOTAL),
            active_params_b=routing.get("active_params_b", ACTIVE_PARAMS_B),
        )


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
