"""APEX-Q: the first benchmark for general periodic reasoning.

    python3 -m evals.apex                           # evaluate the system
    python3 -m evals.apex quintessence-nano.json    # evaluate a checkpoint

A release candidate must score 1.000 on every split.
"""
from __future__ import annotations

import math
import sys

from evals.reference import labels

# name -> (first, last), inclusive
SPLITS = {
    "core": (1, 100),
    "long-context": (1001, 2000),
}
# Planned: hard, adversarial, multilingual, multi-modal, held-out.


def score(answer, split: str) -> tuple[float, float]:
    """Accuracy and its standard error on one split."""
    gold = labels(*SPLITS[split])
    p = sum(answer(n) == want for n, want in gold.items()) / len(gold)
    return p, math.sqrt(p * (1 - p) / len(gold))


def report(answer, title: str) -> bool:
    print(f"APEX-Q · {title}")
    results = {split: score(answer, split) for split in SPLITS}
    for split, (p, se) in results.items():
        print(f"  {split:14s} {p:.3f} ± {se:.3f}")
    return all(p == 1 for p, _ in results.values())


def main() -> int:
    if len(sys.argv) > 1:
        from model.quintessence import Quintessence
        passed = report(Quintessence.load(sys.argv[1]).answer, sys.argv[1])
    else:
        from coprime.pipeline import Pipeline
        passed = report(Pipeline().execute, "system")
    print("  release bar: " + ("met" if passed else "not met"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
