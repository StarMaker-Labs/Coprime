"""Collective reasoning. Agents deliberate; consensus decides.

An agent is a function (state, router) -> Thought. Register it here, then list it under
`agents` for the reason stage in pipeline.toml.
"""
from __future__ import annotations

from collections import defaultdict

from coprime.registry import Registry
from coprime.router import OmniRouter
from coprime.types import State, Thought

AGENTS = Registry("agent")


@AGENTS.register("solver")
def solver(state: State, router: OmniRouter) -> Thought:
    """Answers directly. The baseline every other agent argues with."""
    return Thought("solver", router.route(state.observation))


def consensus(thoughts: list[Thought], quorum: int = 1) -> str:
    """Confidence-weighted vote. Raises when too few agents have spoken."""
    if len(thoughts) < quorum:
        raise RuntimeError(f"quorum not met: {len(thoughts)} of {quorum}")
    weight: dict[str, float] = defaultdict(float)
    for thought in thoughts:
        weight[thought.content] += thought.confidence
    return max(weight, key=weight.get)

# Agents we want next: critic, verifier, planner, historian.
