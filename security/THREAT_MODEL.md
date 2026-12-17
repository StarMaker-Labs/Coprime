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
