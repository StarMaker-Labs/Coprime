# On-call

*Owner: Mark Jansen, Planetary Infrastructure*

## Who gets the page

| Order | Provider / surface | Owner | Escalates to |
|---|---|---|---|
| 1 | `local` (the reference answer) | `mark` | Mark Jansen |
| 2 | `minicpm-o` | `rory.matsuda` | Mark Jansen |
| 3 | router, fallthrough, config | `mark` | Mark Jansen |
| 4 | anything with `owner = "unassigned"` | Mark Jansen, by default | Mark Jansen |

Owner strings come from `ops/slo.toml`, which is authoritative for owner and
budget. `ops/providers.toml` is authoritative for everything operational. See
`[authority]` in that file.

A page with no owner is my page. I would rather be paged twice than have the
field blank.

## The kill switches, by path

| Switch | Path | Scope | When |
|---|---|---|---|
| Per provider | `ops/providers.toml` → `[providers.<name>].enabled` | one provider | first, almost always |
| Process-wide | `flags.toml` → `kill_switch` | every answer | the router itself is wrong |

**Reach for the scalpel first.** `flags.toml` halts every answer including the
reference answer. If you reach for it at 4am you take down the thing you were
diagnosing.

## The privilege

`enabled = true|false` in `ops/providers.toml` removes a provider from the
router **without a deploy and without a revert**. That is a runtime privilege.
It is boundary B-6 in `security/THREAT_MODEL.md`.

- A flip requires a second approver. In an incident, the approver is whoever
  is on the thread and says yes out loud; name them in the review afterwards.
- `local` is never disabled. `never_disable = true`, asserted in
  `tests/test_providers_toml.py`.
- The table owner and the approver are currently the same person for `local`.
  Mark Jansen and Mark are one person and I own the table I would be flipping.
  It is enumerated here rather than defended, and it is open work.

## The rule that matters most

**Fallthrough is silent.** A provider can be at 100% error and the system can
still be correct. Nothing pages you on that except
`ProviderFallthroughSpike`, and it pages because we wrote it down, not because
anything noticed.

Per-provider error rate is an exported metric. It is not a log line we hope to
read.

## Rehearsal

Game day: loss of the local provider. Quarterly, ninety minutes, timeline to
the minute. There has never been an incident here and the error budget has
never been spent, which means either we are extremely good or nobody has
needed this yet. In the absence of incidents, we schedule them.

## The phone

It stays on the pillow. It has never gone off. I am not explaining that.
