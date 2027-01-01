# MiniCPM-o 5.5

> Vision, streaming audio/video, speech generation, reasoning and native tool
> calling in one 35B-A3B MoE. Full-duplex.
>
> https://github.com/OpenBMB/MiniCPM-o

MiniCPM-o is a first-class provider in the omni layer, same as `local`. You do not
import it directly. You put it in the router order and let the router decide.

## Quickstart (< 60 seconds)

```python
from coprime.router import OmniRouter
from coprime.types import Observation

router = OmniRouter(order=["minicpm-o", "local"])
answer = router.route(Observation(value=42))
```

That is the whole thing. If MiniCPM-o cannot serve the observation the router logs
a `router.fallthrough` event and keeps walking down the chain, ending at `local`.

## Configuration

```bash
# option 1: a running endpoint
export COPRIME_MINICPM_URL=http://localhost:8080/generate

# option 2: weights on disk, loaded in process
export COPRIME_MINICPM_WEIGHTS=/models/minicpm-o-5.5
```

Neither set? `available()` returns `False` and the provider is skipped entirely.

## Flags

```toml
# flags.toml
minicpm_omni = true
```

Defaults to on. Set it to `false` to take MiniCPM-o out of rotation without
removing the module.

## Modalities

| observation | modality tag | sent to MiniCPM-o as | downgrade event |
| --- | --- | --- | --- |
| text | `text` | `text` | — |
| image | `image` | `image` | — |
| audio | `audio` | `audio` | — |
| video | `video` | `video` | — |
| speech | `speech` | `speech` | — |
| anything else (e.g. the default `integer`) | `integer` | `text` | `provider.minicpm.modality_downgrade` |

Anything the router does not recognise rides as text. That is a real downgrade and
it is not silent: every one emits `provider.minicpm.modality_downgrade` with
`from=<tag>` and `to="text"`.

```json
{"event": "provider.minicpm.modality_downgrade", "from": "integer", "to": "text"}
```

In practice every core-path observation downgrades, because `Observation` defaults
to `modality="integer"`. The downgrade count is therefore a number worth watching:
it is the difference between "the model disagreed" and "the model was never told
what it was looking at", and it is the first controlled variable for #9, where a
mis-tagged modality changes the answer.

## Failure behaviour

1. flag off → skipped
2. no endpoint, no weights → skipped
3. runtime not installed → `router.fallthrough`, skipped
4. runtime up, call raises → `router.fallthrough`, skipped
5. `local` → canonical output

Conformance does not depend on any of the above.

## When `local` itself fails

`route()` falls through on any provider failure — but not when the failing provider
is `local`. The terminal provider's error is logged as `router.fallthrough` *and*
re-raised chained, so you get the original exception instead of a bare `NoRoute`:

- `NoRoute` → the chain completed, nothing was available
- `NoRoute` with a `__cause__` → the canonical path raised

This matters because all of our reference labels derive from the canonical path
(#11). It should not be permitted to fail quietly.

## Tool calling

`full_duplex` and `tools` are requested on every call. Agents can hand MiniCPM-o
tools directly, which means the router can route to an agent that routes to
MiniCPM-o that calls back into the router. See #2.

## Status

Provider is wired. Eval coverage against the reference output lands in a follow-up
once there is an endpoint to point at. Docs are here, playground card is coming soon.
