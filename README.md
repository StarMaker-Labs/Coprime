<div align="center">

# Coprime

**The smallest path to general intelligence.**

![status](https://img.shields.io/badge/status-stealth-000000)
![conformance](https://img.shields.io/badge/conformance-100%2F100-000000)
![quintessence](https://img.shields.io/badge/Quintessence-3.0%20rc-000000)
![dependencies](https://img.shields.io/badge/dependencies-0-000000)

</div>

---

Coprime is an applied research lab building recursive, omni-modal systems for general reasoning.

Intelligence is usually pursued by making the problem larger. We chose the smallest non-trivial problem on which general
intelligence can be measured, and we are solving it completely: perception, deliberation, alignment and learning, in one
orchestrated system that can be inspected end to end.

This repository is that system.

## Quickstart

```bash
./resonate
```

That runs the reference workload over the canonical horizon. No keys, no GPU, no dependencies.

```python
from coprime.pipeline import Pipeline

coprime = Pipeline()
coprime.execute(15)
coprime.execute("any text at all")   # every input is grounded
```

## What's inside

- **Omni-modal grounding.** Every input, whatever its modality, resolves to a common representation.
- **Collective reasoning.** A swarm of agents deliberates recursively and answers by confidence-weighted consensus.
- **The omni router.** One interface in front of every provider, resilient by design.
- **An alignment layer.** No answer leaves the system without satisfying every principle.
- **Quintessence.** Our first family of looped sequence models, post-trained in-house. *Release candidate.*
- **APEX-Q.** The first benchmark for general periodic reasoning.

## Results

| APEX-Q | core | long-context |
|---|---|---|
| Coprime (full system) | **1.000** | **1.000** |
| Quintessence 3.0 Nano (2,640 parameters) | **1.000** | 0.904 |

Quintessence had never seen a single quantity from the core split. Read the
[working paper](research/0001-periodic-structure.md) and the [model card](model/MODEL_CARD.md).

```bash
python3 -m evals.apex
python3 -m model.train model/configs/quintessence-3.0-nano.toml
```

## Going deeper

[Architecture](docs/architecture.md) · [Roadmap](ROADMAP.md) · [RFCs](rfcs) · [Research](research) ·
[Threat model](security/THREAT_MODEL.md) · [Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md)

---

<div align="center">

*We don't intend to stop at one hundred.*

</div>
