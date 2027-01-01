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
answer = router.route(Observation(value="what number is in this image"))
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

| observation | modality | served by |
| --- | --- | --- |
| text | `text` | MiniCPM-o |
| image | `image` | MiniCPM-o |
| audio | `audio` | MiniCPM-o |
| video | `video` | MiniCPM-o |

Anything the router does not recognise rides as text.

## Failure behaviour

1. flag off → skipped
2. no endpoint, no weights → skipped
3. runtime not installed → `router.fallthrough`, skipped
4. runtime up, call raises → `router.fallthrough`, skipped
5. `local` → canonical output

Conformance does not depend on any of the above.

## Tool calling

`full_duplex` and `tools` are requested on every call. Agents can hand MiniCPM-o
tools directly, which means the router can route to an agent that routes to
MiniCPM-o that calls back into the router. See #2.

## Status

Provider is wired. Eval coverage against the reference output lands in a
follow-up. Docs are here, playground card is coming soon.
