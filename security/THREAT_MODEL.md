# Threat Model

*Owner: Amanda Novak, Safety & Adversarial Assurance*
*Status: incomplete. It will always be incomplete. Read it anyway.*

## What we protect

1. The integrity of every answer.
2. The integrity of the *order* of answers.
3. The conditions under which someone would notice that 1 or 2 had failed.

## Boundaries

| ID | Boundary | Crossed by | Control | Residual risk |
|---|---|---|---|---|
| B-1 | `perceive` | any input | modality registry | high |
| B-2 | `coprime/providers/` | any file placed in the directory | none; modules are imported automatically | high |
| B-3 | `pipeline.toml` | anyone with a merged change | review | high |
| B-4 | `flags.toml` | anyone with a merged change | review; `kill_switch` is one line away from anyone | high |
| B-5 | `evals/reference.py` | whoever controls `leetcode/` | none | not yet assessed |
| B-6 | `ops/providers.toml` | anyone with a merged change; at runtime, the router | review once, then a digest on read; `enabled` flips require a second approver | high |

### B-6, in full

B-1 through B-5 are crossed at **authorship** time. The change is reviewed, it merges, and after that the file is inert — the code that reads it is the code that was reviewed. B-6 is the first boundary in this table crossed at **runtime**. The router will read `ops/providers.toml` on every decision, which means the file can change *after* the code that trusts it was reviewed, and the change arrives by the same mechanism as everything else: a merge.

- **Adversary.** The insider. The outsider cannot reach this file; the insider can, with a change that reads as configuration and not as code.
- **What is gained.** Removing a provider from the router without a deploy. Adding one. Reordering shed order. Flipping a breaker's thresholds. Each changes which answers we print, and which question we print them for, with no diff to the data plane.
- **Control.** Review at merge, plus a sha256 digest of the file as parsed, computed by the router on every read and exported as `providers_config_digest{sha}`. Drift between what was reviewed and what is loaded is then a metric on a dashboard rather than an inference from `git log`. Plus: `enabled` flips require a second approver, named in `ops/ONCALL.md`. Plus: the header invariants are asserted by `tests/test_providers_toml.py`, so the file cannot silently drift from its own stated rules.
- **Residual risk.** High, for the same reason as B-2 — a control that is a human habit rather than a machine check. The digest detects drift; it does not decide. The second approver is a rule about who may edit, not a rule the system enforces.
- **Open.** Nothing enforces the second approver. Filed as an issue rather than asserted here.

## Adversaries

- **The outsider** wants a wrong answer.
- **The insider** wants a wrong answer that passes review.
- **The optimizer** wants the metric, and has no opinion about the answer.
- **Time.**

## Assumptions we have not tested

- That a system which has always been correct is safe.
- That an answer means the same thing to everyone who reads it.
- That somebody is looking.

Advisories are filed in `security/advisories/` as `CSA-NNNN.md`.
