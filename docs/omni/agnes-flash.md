# Agnes-3.1-Flash — the cheap multimodal tier

Provider name: `agnes-3.1-flash` · flag: `agnes_flash` (on by default)

[Agnes-3.1-Flash](https://huggingface.co/Agnes-AI/Agnes-3.1-Flash) is Agnes AI's
multimodal sparse MoE VLM. It is the Flash sibling of the
[Agnes-3.1-Pro](./agnes.md) provider we landed in #21: same family and request
shape, far cheaper per call, and it is the tier that actually accepts image,
audio and video rather than describing them.

## Facts we route on

| fact | value |
| --- | --- |
| LM parameters | ~42B |
| Active per token | ~4.4B |
| Decoder layers | 48 |
| Routed experts | 256, top-8 |
| Shared expert | yes |
| Weights | BF16, 37 safetensors shards, 127.2 GB |
| Context window | 262,144 tokens |

The constants live at module scope in `coprime/providers/agnes_flash.py` and
`tests/test_agnes_flash_provider.py` asserts against them, so the doc and the
code cannot drift apart quietly.

## How it sits in the router

Flash is a *tier*, not a replacement. Order is unchanged and the chain still
ends at `local`:

```
agnes-3.1-flash  ->  agnes-3.1-pro  ->  minicpm-o  ->  local
```

Nothing here is on the core path. No endpoint configured, flag off, or host
unreachable and the router logs `router.fallthrough`, keeps walking, and `local`
answers. The reference output is identical either way.

## The boundary

#22 and #5 are both about providers that can import and call anything. This one
names everything it is allowed to touch:

- **Flag:** `agnes_flash`, checked before `available()` can return true.
- **Runtimes:** the closed `_RUNTIMES` allowlist — `agnes_runtime` and
  `transformers_plugin`. A module is imported by name from that table and
  nowhere else, never from config, an env var, or a request body. There is no
  bare `vllm` entry: vLLM has no module-level `chat`, so it would import the
  whole serving stack at request time and fall through to the next entry.
- **Endpoints:** three env vars (`COPRIME_AGNES_FLASH_URL`,
  `COPRIME_AGNES_FLASH_WEIGHTS`, `COPRIME_AGNES_FLASH_SHARDS_DIR`). Nothing else
  can move the target.
- **Budget:** `REQUEST_TIMEOUT_S = 300` and `MAX_ATTEMPTS = 1`, so the worst
  case on the router's clock is `DEADLINE_MS = 300000`. One attempt, one
  deadline, one fact — asserted against `ops/providers.toml` by
  `test_deadline_matches_the_supervision_table`. A retry here would double the
  wait for a tier whose whole job is being cheap, same reasoning Firecrawl
  settled in #19.
- **Modalities:** `OMNI_MODALITIES`. An unknown tag rides as text and emits
  `provider.agnes_flash.modality_downgrade` rather than being dropped silently.

## Supervision

`[providers.agnes-3.1-flash]` in `ops/providers.toml`, same shape as Firecrawl:
owner, `enabled = false`, `deadline_ms = 300000`, `retries = 0`, a unique
`shed_order = 110` (highest, because Flash is the head of the chain and should
be the first thing to go), `budget_error_rate`, and an `[enablement]` block with
`gate_met = false`. `agnes-3.1-pro` gets a table at `shed_order = 105` in the
same PR, which is half of #22.

## Tag-block stripping

Corpora we ingest are not clean. The Bequest-motive case from the r/LocalLLaMA
PSA was 1,134 visible characters that tokenized to 2,616 tokens because 855 of
them were Unicode **Tags** block code points (U+E0000–U+E007F) carrying
LLM-targeted instructions. `strip_tag_blocks()` removes that range on the way in
and emits `provider.agnes_flash.tagblock_stripped` with the count, so the
surprise arrives as a number instead of as somebody's doubled context bill or
somebody's hijacked request.

The Tags block is not the private-use planes — those are planes 15 and 16
(U+E000–U+E0FF, U+F000–U+FFFF). The range in the code was always correct; the
word was wrong until this revision, and
`test_tag_block_range_is_the_tags_block` now pins the range and asserts it does
not overlap private use.

## Quickstart

```python
from coprime.providers import PROVIDERS

provider = PROVIDERS.resolve("agnes-3.1-flash")()
print(provider.available())  # False with no endpoint configured, which is the point
```

Point it somewhere:

```bash
export COPRIME_AGNES_FLASH_URL=http://localhost:8001/chat
```

## Testing

`tests/test_agnes_flash_provider.py` covers the sanitizer and the Tags/private-use
range, the modality downgrade, the missing-endpoint raise, the runtime allowlist
being a closed set with no bare `vllm`, the budget agreeing with
`ops/providers.toml`, and the router falling through when Flash is unavailable.

More to come: capability-aware routing across the Agnes tiers, and the same
`_RUNTIMES` table on the Pro provider so the family is consistent on the code
side too.
