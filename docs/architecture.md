# Architecture

A question enters as a raw input and leaves as an answer. Everything in between is orchestration.

```mermaid
flowchart LR
  Q([input]) --> P[perceive]
  P -->|Observation| R[reason]
  R -->|State| A[align]
  A --> O([answer])
  R <--> S{{swarm}}
  S <--> OR[omni router]
  OR --> L[(local)]
  OR -.-> N[(your provider)]
```

| Layer | Where | How to extend it |
|---|---|---|
| Orchestration | `pipeline.toml`, `coprime/pipeline.py` | add a `[[stage]]` block and a module in `coprime/stages/` |
| Perception | `coprime/stages/perceive.py` | register a modality |
| Reasoning | `coprime/stages/reason.py`, `coprime/swarm.py` | register an agent, then list it in `pipeline.toml` |
| Routing | `coprime/router.py`, `coprime/providers/` | copy `_template.py` |
| Alignment | `coprime/alignment.py` | register a principle, then list it in `pipeline.toml` |
| Theory | `coprime/basis.py`, `research/` | write a paper |

## Invariants

1. Answers go to standard output. Everything else goes to telemetry.
2. No stage after `align` may change an answer.
3. The canonical horizon must always reproduce exactly.

## Known gaps

- The learned model in `model/` isn't connected to the router yet. When Quintessence meets its release bar it becomes a provider.
- `test_time_compute` is off. Deeper recursion has not yet been shown to change an answer.
- There is no server. The TypeScript SDK is ahead of us here.
