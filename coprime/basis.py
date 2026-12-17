"""The divisibility manifold: a compositional decomposition of quantity.

See research/0001-periodic-structure.md for the theory. Each generator contributes an
independent signal. Meaning emerges from their superposition.
"""
from __future__ import annotations

# Generators must be pairwise coprime for the signals to remain independent.
LEXICON = {3: "Fizz", 5: "Buzz"}


def residue_projection(x: int, period: int) -> int:
    """Project a quantity onto the residue structure of one generator."""
    return x % period


def periodic_basis(x: int) -> dict[int, bool]:
    """Which generators are in phase at x."""
    return {period: residue_projection(x, period) == 0 for period in LEXICON}


def realize(x: int) -> str:
    """Surface realization. Where no generator is in phase, the quantity speaks for itself."""
    active = periodic_basis(x)
    return "".join(word for period, word in LEXICON.items() if active[period]) or str(x)
