# Contributing

Thank you for building with us. A few things keep us moving together.

## Before you start

- Find or open an issue. Work without an issue can't be planned, and work that isn't planned can't be celebrated.
- For anything that adds a layer, write an RFC. Copy `rfcs/0000-template.md`.

## Making a change

- Keep the conformance check passing: `./resonate` must reproduce the canonical output exactly.
- Put new capabilities behind a flag in `flags.toml`.
- Extend through the existing seams where you can: a provider, an agent, a modality, a principle, a stage. See
  `docs/architecture.md`.
- Check `docs/glossary.md` before you name something.

## Your pull request

- Describe what, why and how. Link the issue.
- If it adds a provider, add a boundary to `security/THREAT_MODEL.md` and a block to `ops/slo.toml`.
- If it touches the model, update `model/MODEL_CARD.md`.
- If it removes something, say what depended on it.

## Review

Reviewers look for different things, and that is by design. Colleagues' approval and a passing conformance check are
what it takes to merge.
