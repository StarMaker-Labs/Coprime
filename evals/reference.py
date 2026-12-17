"""Reference labels for every benchmark.

The labels come from leetcode/412_fizz_buzz.py, which predates the lab. We have audited it
repeatedly and have not found an error. Do not move that file without updating this one.
"""
from __future__ import annotations

import runpy
from functools import cache
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "leetcode" / "412_fizz_buzz.py"


@cache
def _generator():
    """The file's one function, taken as we found it, under whatever name."""
    found = [f for name, f in runpy.run_path(str(SOURCE)).items()
             if callable(f) and not name.startswith("_")]
    assert len(found) == 1, f"{SOURCE.name} should define exactly one function"
    return found[0]


def labels(start: int, stop: int) -> dict[int, str]:
    """Gold answers for start..stop, inclusive."""
    gold = _generator()(stop)
    return {n: gold[n - 1] for n in range(start, stop + 1)}
