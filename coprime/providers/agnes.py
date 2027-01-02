"""Agnes-3.1-Pro — the 1M-context reasoning tier, second in the chain.

Registered in PR #21 with no table in ops/providers.toml (Amanda's #22) and
supervised since PR #28. 147B MoE, 1M context window, multimodal in, text out.

Core path: no endpoint, no flag, unreachable host — the router logs
`router.fallthrough`, keeps walking, and `local` answers. The canonical output is
the same either way.

Four things this provider is deliberate about, because #22, #5 and Yvan's pass
over #28 all landed:

1. **A declared boundary.** The flag, the runtime allowlist, the supervision
   constants, the modality table and the tag-block range are all named at module
   scope. No module name comes from config, an env var, or a request body.
2. **The Flash treatment.** Flash got one attempt and one deadline in #23; Pro is
   the tier it falls through *to*, so the same discipline here costs the router
   one deadline and not a wedged socket. Declared below, asserted against
   `ops/providers.toml` by tests/test_provider_inventory.py.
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
from coprime.registry import PROVIDERS
from coprime.types import Observation

NAME = "agnes-3.1-pro"
FLAG = "agnes_moe"

# Modality tags we know how to hand to Agnes. Everything else rides as text, and
# the downgrade is instrumented rather than silent. Same table Flash and MiniCPM-o
# ship.
OMNI_MODALITIES = frozenset({"image", "audio", "video", "speech", "text", "embedding"})

# Model facts we route on, not facts we advertise.
MODEL_ID = "agnes-3.1-pro"
PARAMETERS_B = 147
EXPERTS = 64
ACTIVE_EXPERTS = 8
CONTEXT_BUDGET_TOKENS = 1_000_000
ROUGH_CHARS_PER_TOKEN = 4

# The closed runtime allowlist. Importable by name, from this table, and nowhere
# else — that is the whole content of the declaration. Same table as Flash, in the
# same order, and asserted equal in both directions by
# tests/test_provider_inventory.py::test_the_two_runtime_tables_are_the_same_table.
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
    if weights and os.path.isdir(weights):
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
    """What we hand the tier. Anything we do not know how to send rides as text,
    and the downgrade is an event rather than a shrug."""
    modality = getattr(observation, "modality", None) or "text"
    if modality in OMNI_MODALITIES:
        return modality
    telemetry.event(
        "provider.agnes.modality_downgraded",
        declared=modality,
        sent="text",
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
    policy = "native" if tokens <= CONTEXT_BUDGET_TOKENS else "chunked"

    return {
        "provider": NAME,
        "endpoint": endpoint,
        "model": MODEL_ID,
        "runtime": _runtime(),
        "modality": resolve_modality(observation),
        "observation": clean,
        "tokens": tokens,
        "tagblocks_removed": removed,
        "context_policy": policy,
        "deadline_ms": DEADLINE_MS,
        "attempts": MAX_ATTEMPTS,
    }


def _runtime() -> str | None:
    """First declared entry that actually imports. The allowlist is closed, so
    this can only ever return one of the two names in `_RUNTIMES`."""
    for module_name, entry in _RUNTIMES:
        try:
            module = importlib.import_module(module_name)
        except Exception:  # noqa: BLE001 — an absent runtime is a fact, not a crash
            continue
        if hasattr(module, entry):
            return f"{module_name}.{entry}"
    return None


def _record_routing(request: dict) -> None:
    """Discrete expert selection is the sharpest boundary we own, so it is the
    boundary we instrument hardest: which tier, which modality, what it cost."""
    telemetry.event(
        "provider.agnes.routed",
        provider=NAME,
        modality=request["modality"],
        tokens=request["tokens"],
        tagblocks_removed=request["tagblocks_removed"],
        context_policy=request["context_policy"],
        runtime=request["runtime"],
    )


def _call_http(request: dict) -> str:
    """One attempt, one deadline. A wedged endpoint costs the router a fallthrough,
    not two stacked deadlines in the chain."""
    body = json.dumps(
        {
            "model": request["model"],
            "modality": request["modality"],
            "messages": [{"role": "user", "content": request["observation"]}],
        }
    ).encode("utf-8")

    for attempt in range(MAX_ATTEMPTS):
        req = urllib.request.Request(
            request["endpoint"],
            data=body,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as response:
                payload = json.loads(response.read().decode("utf-8"))
            telemetry.event(
                "provider.agnes.answered",
                provider=NAME,
                attempt=attempt + 1,
            )
            return str(payload.get("answer", payload))
        except Exception as error:  # noqa: BLE001 — the fallthrough is the point
            telemetry.event(
                "provider.agnes.attempt_failed",
                provider=NAME,
                attempt=attempt + 1,
                error=type(error).__name__,
            )

    raise AgnesUnavailable(f"{NAME} did not answer within {MAX_ATTEMPTS} attempt(s)")


def _call_local(request: dict) -> str:
    """Weights are on disk. Same closed allowlist, same declaration."""
    declared = _runtime()
    if declared is None:
        raise AgnesUnavailable(
            f"{NAME} weights present but no entry in _RUNTIMES imported"
        )
    module_name, entry = declared.split(".", 1)
    handler = getattr(importlib.import_module(module_name), entry)
    return str(handler(request["observation"]))


class AgnesProvider:
    """The registered provider. `agnes-3.1-pro` in the registry and in the table."""

    name = NAME

    def available(self) -> bool:
        """An endpoint in the environment and the gate. `enabled = true` in the
        table is a decision, and this is the other half of it."""
        if _endpoint() is None:
            return False
        return enabled(FLAG)

    def infer(self, observation: Observation) -> str:
        endpoint = _endpoint()
        if endpoint is None:
            raise AgnesUnavailable("no Agnes endpoint or weights configured")
        request = plan_request(observation, endpoint)
        _record_routing(request)
        if request["endpoint"].startswith(("http://", "https://")):
            return _call_http(request)
        return _call_local(request)
