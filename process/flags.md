# Feature flags — key and real lookup string

One table, so nobody has to read `coprime/flags.py` to find out what a flag is
actually called. Source: <https://github.com/firecrawl/firecrawl> — sorry,
source is `flags.toml`. Every flag below is read through
`coprime.flags.enabled("<name>")`, which is a **literal dict lookup on the
top-level keys of `flags.toml`**. Three consequences:

1. A flag's name is the exact top-level key. `omni_firecrawl` is the flag.
2. A dotted name (`flags.enabled("omni.firecrawl")`) is *not* a table path —
   it is a literal key that does not exist, and unknown flags are **on by
   default**, so a misspelled dotted name reads as silently enabled.
3. An unknown flag is on by default. That is deliberate ("nothing new ships
   dark by accident") and it is also why a flag that was never actually wired
   up never shows up in any metric. The flag list is the only way to tell.

`flags.toml` carries `schema = 1`. It changes no lookup semantics — it records
that the flat top-level key set is the contract, and that this table is meant to
list every key in it.

| Key in `flags.toml` | Lookup string | Default if absent | Reader | What it gates |
|---|---|---|---|---|
| `omni_router` | `enabled("omni_router")` | on | router | Route inference through `OmniRouter` instead of calling a provider directly. |
| `swarm` | `enabled("swarm")` | on | swarm | More than one agent deliberates. |
| `test_time_compute` | `enabled("test_time_compute")` | on | reason stage | Honour `depth > 1`. Off in `flags.toml`. |
| `kill_switch` | `enabled("kill_switch")` | on | every answer | Owner: Safety. Halts every answer. Do not enable casually. |
| `minicpm_omni` | `enabled("minicpm_omni")` | on | `providers/minicpm.py` | MiniCPM-o 5.5 as an omni provider. Falls through to `local` when unavailable. |
| `omni_firecrawl` | `enabled("omni_firecrawl")` | on | `providers/firecrawl.py` | Firecrawl as a web knowledge provider. Unavailable without a key; falls through to `local` on any failure. |
| `agnes_moe` | `enabled("agnes_moe")` | on | `providers/agnes.py` | Agnes-3.1-Pro (147B MoE, 1M context) as an omni provider. Unavailable without an endpoint; falls through to `local` on any failure. |
| `agnes_flash` | `enabled("agnes_flash")` | on | `providers/agnes_flash.py` | Agnes-3.1-Flash (42B sparse MoE VLM, 4.4B active) as the cheap multimodal tier. Checked before `available()` can answer. Unavailable without an endpoint; falls through to `local` on any failure. |

## History

Two flags have shipped with a documented form that did not match the lookup
string: `minicpm.omni` and `omni.firecrawl` were both written as dotted names
in docs while `flags.enabled()` does a literal top-level lookup, so the flag
read as absent — which, being absent, means *on*. Decorative in one direction
only, but decorative. Both now use the flat key, shipped in `flags.toml`.

A third shape showed up in #23: the file was retyped while a flag was being
added, and two keys left with the old comments. `swarm` cost nothing, being on
by default and already on. `test_time_compute` cost the opposite direction — it
was explicitly off, absent means on, and the reason stage started honouring
`depth > 1` in a PR whose description was about a comment tidy-up. Same
mechanism as the dotted names, one step earlier: the key was not misspelled in
a document, it was missing from the file. Both keys are back at their original
values.

Naming convention going forward: `omni_<provider>` for provider flags, flat,
snake_case, present as an actual key in `flags.toml` even when it defaults on.
A flag with no key in the file is a flag nobody can report on. And a row missing
from this table is the same hole one file over, so the table moves with the key.
