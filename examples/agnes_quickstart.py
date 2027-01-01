"""Agnes-3.1-Pro quickstart — the whole integration in twenty lines.

    export COPRIME_AGNES_URL=http://localhost:8321/generate
    python examples/agnes_quickstart.py

No endpoint? Nothing breaks. `available()` is False, the router falls through,
and `local` answers. That is the design.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from coprime.providers.agnes import (
    AgnesProvider,
    CONTEXT_BUDGET_TOKENS,
    EXPERTS_ROUTED,
    EXPERTS_TOTAL,
    plan_request,
    resolve_modality,
)
from coprime.types import Observation


def main() -> int:
    provider = AgnesProvider()
    observation = Observation(value="what does this spectrogram show?", modality="image")

    print(f"provider        : agnes-3.1-pro")
    print(f"flag            : agnes_moe")
    print(f"available       : {provider.available()}")
    print(f"modality        : {resolve_modality(observation)}")
    print(f"experts         : top-{EXPERTS_ROUTED} of {EXPERTS_TOTAL}")
    print(f"context budget  : {CONTEXT_BUDGET_TOKENS:,} tokens")

    if not provider.available():
        print("\nno endpoint configured — set COPRIME_AGNES_URL and re-run.")
        print("the router would fall through to `local` right about now. ✅")
        return 0

    print(f"\nanswer          : {provider.infer(observation)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
