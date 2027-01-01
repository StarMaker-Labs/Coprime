# Agnes-3.1-Pro

Multimodal MoE as a first-class omni provider.

- upstream: [Agnes-AI/Agnes-3.1-Pro](https://huggingface.co/Agnes-AI/Agnes-3.1-Pro)
- provider: `coprime/providers/agnes.py`, registered as **`agnes-3.1-pro`**
- flag: `agnes_moe` in `flags.toml` (defaults on)

## What it is

| fact | value |
| --- | --- |
| LM params | ~147B |
| active params / token | ~8.3B |
| routing | 512 experts, top-10 |
| attention | hybrid linear + sparse |
| context | 1M configured (YaRN) |
| weights | BF16, ~396 GB across 139 shards |
| modalities | image, audio, video, speech, text, embedding |

## Why the omni layer wants it

MiniCPM-o covers full-duplex vision/audio. Firecrawl covers the web. Agnes covers
the thing neither of them is good at: **very long, multimodal observations**.
A 1M ceiling means the router can prefer it for observations that would otherwise
have to be chunked or summarised, which is also where our long-context work
(#1) and the capacity question (#8) meet the routing layer.

## Wiring

The provider is discovered because it lives in `coprime/providers/` — same as every
other provider. To make it *available*, point at an endpoint:

```sh
# HTTP serving stack (vLLM / sglang / whatever is serving the shards)
export COPRIME_AGNES_URL=http://localhost:8321/generate

# or local weights
export COPRIME_AGNES_WEIGHTS=/models/agnes-3.1-pro/model-00001-of-00139.safetensors

# or a shard directory
export COPRIME_AGNES_SHARDS_DIR=/models/agnes-3.1-pro
```

No endpoint → `available()` is `False` and the router walks past it. That is a
normal state, not an error.

```python
from coprime.providers.agnes import plan_request, resolve_modality

resolve_modality(observation)      # "image" | "audio" | ... | "text"
plan_request(observation, url)     # the request body we would send
```

## Behaviour worth knowing

**Modality downgrade is instrumented.** A tag outside the known set is sent as
`text` and emits `provider.agnes.modality_downgrade` with `{"from": <tag>, "to":
"text"}`. If that counter is climbing, the model was never told what it was
looking at — it did not "disagree" with us.

**Context is checked before the call.** Roughly 4 chars per token; over
`CONTEXT_BUDGET_TOKENS` (1,000,000) the request is marked
`context_policy = "yarn_pass_through"` and `provider.agnes.context_downgrade`
fires. The 1M number is a measured variable here, not a marketing claim.

**Expert load is reported.** When the serving stack returns a `routing` block we
emit `provider.agnes.expert_load` with `routed`, `total` and `active_params_b`.
That is the number that explains the 8.3B-active behaviour.

## Failure story

Unreachable host, missing runtime, bad shard — anything raised inside `infer()`
propagates to the router, which logs `router.fallthrough` and continues down the
chain to `local`. Conformance does not depend on Agnes being up. Ever.

## Follow-ups

- `[[providers.agnes]]` table in `ops/providers.toml` (supervision + the
  "every registered provider has a table" invariant)
- expert-load and context-downgrade panels in the dashboard
