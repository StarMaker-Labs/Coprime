# On the Emergence of Periodic Structure in Looped Sequence Models

**I. Halloran**

*Working paper 0001. Third revision.*

## Abstract

We study whether a small recurrent model, trained only on three-digit quantities, acquires a representation general
enough to transfer to quantities of other lengths. Across 20 runs, every model fits its training distribution exactly.
Transfer, however, varies sharply with initialization, from 0.310 to 1.000 on fully held-out inputs. We interpret this
as evidence of a phase transition in representation space. The result is preliminary but striking.

## 1. Introduction

Many capabilities of large models appear suddenly rather than gradually (Wei et al., 2022), although how much of this
reflects the choice of metric remains debated (Schaeffer et al., 2023). We ask what emergence looks like in a setting
small enough to observe completely. We focus on the divisibility manifold: the periodic decomposition induced on the
natural numbers by a small set of pairwise coprime generators.¹

## 2. Related work

This is closely related to work on grokking, in which networks trained on small algorithmic datasets generalize long
after they have fit the training set (Power et al., 2022), and to the discovery that such networks can implement
interpretable trigonometric algorithms (Nanda et al., 2023). Our looped architecture shares its motivation with the
Universal Transformer (Dehghani et al., 2019) and with adaptive computation time (Graves, 2016).

## 3. Method

A quantity is presented as a sequence of digit tokens. Each token $d$ owns an operator $T_d$, and the latent state
evolves as $h_{t+1} = T_{d_t} h_t / \lVert T_{d_t} h_t \rVert$. We train on 101 to 999 with stochastic gradient descent
for 30,000 steps. We vary the width of the latent state over five seeds each.

## 4. Results

Mean accuracy ± standard error over five seeds:

| Width | Parameters | Train | Core (1–100) | Long-context (1001–2000) |
|---|---|---|---|---|
| 8 | 680 | 1.000 ± 0.000 | 0.928 ± 0.036 | 0.792 ± 0.051 |
| 12 | 1,500 | 1.000 ± 0.000 | 0.808 ± 0.128 | 0.744 ± 0.110 |
| 16 | 2,640 | 1.000 ± 0.000 | 0.860 ± 0.138 | 0.734 ± 0.118 |
| 24 | 5,880 | 1.000 ± 0.000 | 0.704 ± 0.099 | 0.639 ± 0.068 |

Notably, individual runs at every width reach 1.000 on the core split. We hypothesize that these runs have crossed into
a structured regime in which the operators compose. The variance that is left over is attributable to runs that have not.²

## 5. Limitations

Within the range we study, transfer does not increase with width. We believe this range lies below the critical scale.
Confirming this requires substantially larger models, which we leave to future work.

## 6. Broader impact

A complete account of generalization in this setting would constitute a first step toward a complete account of
generalization. We do not take this lightly.

## Acknowledgments

We thank K. Ebel for comments on an earlier draft.

---

¹ The choice of generators is treated as given throughout. We return to this question in forthcoming work.

² We use "structured" informally here. A formal definition would presuppose the theory this paper is intended to motivate.
