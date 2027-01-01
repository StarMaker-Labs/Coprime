# Firecrawl — the web as a modality 🌐

> Provider `firecrawl` · capabilities `web`, `text` · flag `omni_firecrawl` (default on)
> Upstream: <https://github.com/firecrawl/firecrawl>

Firecrawl connects an agent to the web. In Coprime it is a provider like any other:
it registers itself, the router tries it, and if it is unavailable the router falls
through to the next provider. No special wiring, no special case.

```toml
# pipeline.toml
providers = ["minicpm-o", "local"]
```

That is the whole integration. Firecrawl is a **knowledge** provider — it supplies
context for the reason stage rather than competing with `local` for the canonical
answer — so it does not need to be in the canonical path. Put it in the chain when
you want the platform to scrape what it is shown:

```toml
providers = ["firecrawl", "minicpm-o", "local"]
```

## Configuration

| Variable | Meaning | Default |
|---|---|---|
| `FIRECRAWL_API_KEY` | Hosted API key | — (provider reports unavailable) |
| `COPRIME_FIRECRAWL_KEY` | Same key, lab-prefixed | — |
| `COPRIME_FIRECRAWL_ENDPOINT` | Base URL, for self-hosted Firecrawl | `https://api.firecrawl.dev/v1` |

Feature flag — a plain top-level key in `flags.toml`, shipped in this revision:

```toml
omni_firecrawl = true
```

(An earlier draft documented a `[omni] firecrawl` section. A dotted table is not a
key: `flags.enabled("omni.firecrawl")` does a literal lookup, so the nested form
would read as absent. Hence `omni_firecrawl`, matching `minicpm_omni`.)

## Behaviour

1. `available()` — flag on and a key present. Otherwise the router skips it silently.
2. `infer()` — looks for a URL on the observation: the observation's `reference`,
   then the grounded payload in `observation.value`, which may be a perception dict
   carrying `url`, `uri`, `href`, `source_url`, `link` or `reference`, or a bare
   string that is itself a URL.
3. No URL? That is not an error. The observation is handed back untouched (its
   reference, title, text or plain string form) and the router continues down the
   chain. Telemetry: `provider.firecrawl.no_target`.
4. URL found? `POST /scrape` with `formats: ["markdown"]`, 20s timeout, truncated to
   8,000 chars so a scrape cannot blow the reason stage's budget.
5. Any transport failure raises `FirecrawlUnavailable`, which the router records as
   `router.fallthrough`. Conformance is unaffected: Firecrawl is never the fallback.

## Supervision

`ops/providers.toml` carries a table for it: `enabled = false` until a key is in the
environment and the enablement gate has evidence, `deadline_ms = 20000` (one scrape,
matching the provider's own timeout), `shed_order = 90` — it sheds ahead of
`minicpm-o` and always behind `local`, because there is no canonical answer to lose.

## Telemetry

| Event | When |
|---|---|
| `provider.degraded` | Module failed to import — discovery keeps going |
| `provider.firecrawl.scrape` | A URL was found and scraped |
| `provider.firecrawl.no_target` | Observation carried no URL |
| `provider.firecrawl.empty` | Scrape succeeded, document was empty |
| `router.fallthrough` | Firecrawl raised; chain continued |

## Examples

### SDK

```ts
import { Coprime } from "@coprime/sdk";

const client = new Coprime({ providers: ["firecrawl", "local"] });
const answer = await client.route({
  url: "https://github.com/firecrawl/firecrawl",
  modality: "web",
});
```

### CLI

```bash
coprime route --provider firecrawl --url https://example.com
```

## What this unlocks

- **Perception of the web.** The omni layer could see an image (#9) and a modality
  downgrade; now it can see a page. That is the missing modality in WS-2.
- **Grounding for traces.** Ines's reasoning-trace work (#12) needs sources that are
  not already in the context window.
- **Agents with tools.** Firecrawl is an agent that routes; the router routes to it;
  the loop closes. 🔥

## Follow-ups

- [ ] End-to-end scrape tests against a fixture server
- [ ] `crawl` (multi-page) and `extract` endpoints as separate capabilities
- [ ] Cost-aware routing: scrapes are not free, and `router.py` already has the comment

---

*See also: [MiniCPM-o 5.5](./minicpm.md) · [the omni router RFC](../rfcs/0001-omni-router.md)*
