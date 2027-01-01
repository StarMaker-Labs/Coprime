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
- **Runtimes:** the closed `_RUNTIMES` allowlist. A module is imported by name
  from that table and nowhere else — never from config, an env var, or a request
  body.
- **Endpoints:** three env vars (`COPRIME_AGNES_FLASH_URL`,
  `COPRIME_AGNES_FLASH_WEIGHTS`, `COPRIME_AGNES_FLASH_SHARDS_DIR`). Nothing else
  can move the target.
- **Budget:** `REQUEST_TIMEOUT_S` and `MAX_ATTEMPTS = 2` with linear backoff, so
  a wedged endpoint costs a fallthrough instead of the router.
- **Modalities:** `OMNI_MODALITIES`. An unknown tag rides as text and emits
  `provider.agnes_flash.modality_downgrade` rather than being dropped silently.

## Tag-block stripping

Corpora we ingest are not clean. The Bequest-motive case from the r/LocalLLaMA
PSA was 1,134 visible characters that tokenized to 2,616 tokens because 855 of
them were private-use Unicode tag blocks (U+E0000–U+E007F) carrying
LLM-targeted instructions. `strip_tag_blocks()` removes that range on the way in
and emits `provider.agnes_flash.tagblock_stripped` with the count, so the
surprise arrives as a number instead of as somebody's doubled context bill or
somebody's hijacked request.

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

`tests/test_agnes_flash_provider.py` covers the sanitizer, the modality
downgrade, the missing-endpoint raise, the runtime allowlist being a closed set,
and the router falling through when Flash is unavailable.

More to come: capability-aware routing across the Agnes tiers, and a row for
this provider in `ops/providers.toml` so Mark's assertion from #20 stays green.
