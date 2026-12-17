# RFC 0001: The Omni Router

- **Status:** Accepted
- **Author:** Rory Matsuda
- **Areas touched:** architecture

## Summary

one interface in front of every model, tool and modality we'll ever support. you hand it an observation, it finds a
provider that can answer, you get an answer. everything behind it is swappable ✨

## Motivation

right now the pipeline calls one function. that works, but it means every new capability needs a code change in the core.
with a router, adding a capability is adding a file. this unlocks basically everything on the roadmap.

## Design

- `Provider`: a small contract with `available()` and `infer()`
- a registry with auto-discovery, so providers just show up
- `OmniRouter`: tries providers in order and falls through on failure, so we're resilient by design
- `local` is always last, so there is always an answer

## Alternatives considered

- **Do nothing.** doesn't scale past one provider.
- **An off-the-shelf gateway.** great projects out there and we should support all of them, as providers.

## Impact by area

| Area | Impact | Acknowledged by |
|---|---|---|
| Safety | every provider is a new boundary. Each needs an entry in the threat model before it is enabled. | Amanda |
| Language | "fallthrough" is under review. | Helen |
| Operations | Every provider needs a timeout, a budget and an owner. | Mark |
| Launch | "Omni" tests well. | Lauren |
| Plan | Tracked as workstream WS-2. | Scott |

## Discussion

**Konrad:** What does it route to?

**Rory:** just `local` for now but that's the beauty of it 🚀

**Konrad:** So it is a function call.

**Ines:** We would characterize it as a policy over functions.

## Unresolved questions

- How should the router choose between two providers that are both correct?
- Can the router route to another router?
