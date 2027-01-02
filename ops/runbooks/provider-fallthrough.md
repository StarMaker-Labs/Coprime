# Runbook: provider fallthrough

*Owner: Mark Jansen, Planetary Infrastructure* · *Config: `ops/providers.toml`* · *Objectives: `ops/slo.toml`*

> **Deep-links are the contract.** Every `[[alerts]]` entry in
> `ops/providers.toml` points at a `#heading` in this file — path *and*
> heading, both required — and `tests/test_providers_toml.py` verifies both.
> A heading below is therefore part of the alert table: rename one and you
> change what pages read, so make the rename in the same PR as the alert.
>
> **Slug rule, stated once here and implemented once in the test as
> `heading_slug()`:** lowercase; every character that is not alphanumeric or a
> space becomes a separator; each run of separators collapses to exactly one
> `-`. `Is it down for everyone, or just for us?` →
> `is-it-down-for-everyone-or-just-for-us`. One decoder, so the check and the
> page can never disagree about which value the link carries.

The router already falls through. That means a broken provider is a latency
problem before it is a correctness problem, and a latency problem is easy to
miss, because the answer still arrives.

## Fallthrough is silent

A provider can be at 100% error and the system can still be correct. Every
question that provider would have answered gets answered by whatever is next
in shed order, and if the answer is the same integer, nobody downstream can
tell the difference. There is no user-visible symptom. Pages take longer.

This is why the alarm is on **fallthrough rate** and not on error rate. Error
rate tells you a provider is unhealthy. Fallthrough rate tells you the system
answered a different question and printed the right label.

```promql
rate(provider_fallthrough_total{to="local"}[5m]) / rate(provider_infer_total[5m])
```

Above 0.05 for 10 minutes is a page. Do that before you do anything else.

## Which signal moves first

In order, roughly one after another:

1. `provider_infer_seconds` p99 for one provider. The deadline is being hit.
2. `provider_infer_total{status="timeout"}` climbing for that provider.
3. `provider_breaker_state` for that provider going 1.
4. `provider_fallthrough_total{from=<provider>,to="local"}` climbing.
5. End-to-end p99, if enough traffic was on that provider.

If you are reading 5 first, you are late.

## Confirming which provider is bleeding

```promql
topk(1, sum by (provider) (rate(provider_infer_total{status="error"}[5m])))
```

Then check whether it is one provider or all of them. One provider is that
provider's problem. All of them is a network, a clock, or the router — and the
router is ours.

## Killing a provider

Two switches. Reach for the scalpel first.

| Switch | Path | Scope |
|---|---|---|
| Per provider | `ops/providers.toml` → `[providers.<name>].enabled = false` | one provider |
| Process-wide | `flags.toml` → `kill_switch = true` | every answer |

`flags.toml` is the sledge. If you reach for it at 4am you take down the thing
you were diagnosing. Use it when the router itself is wrong.

A per-provider flip requires a second approver, because it is a runtime
privilege and B-6 says so. In an incident the approver is whoever is on the
thread and says yes out loud. Name them in the review afterwards.

## The reference answer broke

`provider_breaker_state{provider="local"} == 1`. There is nowhere below local
to fall through to, so this is not a degradation. It means the reference
answer stopped being the reference answer, and everything printed since the
open is a different question wearing the right label.

1. Page. Do not wait for the second probe.
2. Stop trusting answers printed since the open. Record the window in UTC.
3. Look at what feeds it: `leetcode/`, the parser. That is B-5, the least
   assessed boundary in the model, and it is the usual suspect.
4. Do not restart anything before you have the digest. See below.

## Config drift

`providers_config_digest` is a sha256 of `ops/providers.toml` as parsed, taken
by the router on every read. Two digests in the same window means replicas
loaded different files. That is B-6 and it means the control plane moved and
nobody told us.

1. `git log -p ops/providers.toml` and find the merge.
2. Compare against what the router actually loaded. Do not assume.
3. If a replica loaded an unreviewed version, it is an incident review, not a
   ticket review.

## Breaker stuck open

`provider_breaker_state == 1` for 2 minutes on a provider that looks healthy.

- Check `half_open_probes`. A stuck open usually means the probes are going to
  a provider that is up but slow, and every probe eats the deadline.
- Check `available()`. A provider that is up and unavailable is a question for
  its owner, not for the router.
- Check whether anything is shedding into it. Shed traffic that hits a
  deadline looks identical to real traffic from here.

## Is it down for everyone or just for us

Fallthrough tells you it is down for us. To tell whether it is down for
everyone, ask the owner and look at their side. If you cannot reach an owner,
you are looking at a provider table with `owner = "unassigned"`, which is a
finding and not an inconvenience.

## What good looks like

Nothing. Conformance green, `local` answering, fallthrough flat at zero, one
digest. Boring is good. An unspent error budget means we are moving too
slowly, and I have the slide to prove it.
