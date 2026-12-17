# Quintessence 3.0

Quintessence is a family of looped, norm-preserving sequence models for general periodic reasoning. The name is
an old one: the fifth element, which the ancients held to compose everything above the ordinary four.

| | Nano | Mini | Pro | Ultra |
|---|---|---|---|---|
| Parameters | 2,640 | *TBD* | *TBD* | *TBD* |
| Status | release candidate | planned | planned | planned |

Internal generations 1 and 2 were not released.

## Model details

- **Architecture:** each digit token owns a learned transition operator on a 16-dimensional latent sphere. The model
  reads a quantity left to right and decodes an intent from its final latent state.
- **Training data:** the 899 three-digit quantities. The canonical horizon (1 to 100) is fully held out.
- **Post-training:** *in progress*
- **Reasoning traces:** *planned*
- **Modalities:** integer, text (by grounding). Image, audio and video: *planned*
- **Training compute:** under ten seconds on one CPU core. We consider the family severely under-scaled.

## Evaluation

| APEX-Q split | Quintessence 3.0 Nano | Release bar |
|---|---|---|
| core | 1.000 ± 0.000 | 1.000 |
| long-context | 0.904 ± 0.009 | 1.000 |

Interestingly, performance on the core split is perfect even though the model has never observed a one- or two-digit
quantity. The long-context gap is an interesting failure mode warranting further study. Until it closes, Quintessence 3.0
remains a release candidate.

## Intended use

*To be completed.*

## Risks and limitations

*To be completed with Safety.*

## Societal impact

*To be completed.*
