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

Defaults to on. "Defaults on" here does not mean on is the safer side of the
switch; it means the endpoint is usually absent and the router will notice, so the
provider is only in rotation when something explicitly points at it via
`COPRIME_MINICPM_URL` or `COPRIME_MINICPM_WEIGHTS`. Set it to `false` to take
MiniCPM-o out of rotation without removing the module.

## Modalities

| observation | modality tag | sent to MiniCPM-o as | downgrade event |
| --- | --- | --- | --- |
| text | `text` | `text` | — |
| image | `image` | `image` | — |
| audio | `audio` | `audio` | — |
| video | `video` | `video` | — |
| speech | `speech` | `speech` | — |
| anything else (e.g. the default `integer`) | `integer` | `text` | `provider.minicpm.modality_downgrade` |

Anything the router does not recognise is sent as text, and every such send emits
`provider.minicpm.modality_downgrade` with `from=<tag>` and `to="text"`.

**Why the event is called `downgrade`.** *De-* + *gradus*: a step down. Barlow's
review (Helen, on this PR) asks whether the name smuggles in a ranking — text
below image — and whether `modality_narrowed` or `modality_carried_as_text` would
say the same thing without it. Possibly. We are keeping `downgrade` for now, for
one reason: the step down is not in rank, it is in information. The observation
loses the tag that told the model what it was looking at, and that tag is the
controlled variable for #9. If the name ever has to change, it is a one-line
rename today and a schema migration in a quarter — which is the right ordering to
find out in.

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
