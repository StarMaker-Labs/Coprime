"""Recursive deliberation: the swarm thinks, reads its own thoughts, and thinks again."""
from __future__ import annotations

from coprime import flags
from coprime.router import OmniRouter
from coprime.swarm import AGENTS, consensus
from coprime.types import State


def run(state: State, config: dict) -> None:
    order = config.get("providers", []) if flags.enabled("omni_router") else []
    router = OmniRouter(order)
    agents = config.get("agents", ["solver"]) if flags.enabled("swarm") else ["solver"]
    depth = config.get("depth", 1) if flags.enabled("test_time_compute") else 1
    for _ in range(depth):
        for name in agents:
            state.thoughts.append(AGENTS.resolve(name)(state, router))
        state.answer = consensus(state.thoughts, config.get("quorum", 1))
