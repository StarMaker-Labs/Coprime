"""The alignment layer. No answer leaves the system without passing every principle.

A principle is a function (state) -> bool. Principles are listed for the align stage in
pipeline.toml and evaluated in order. They never modify an answer; they only withhold it.
"""
from __future__ import annotations

from coprime import flags, telemetry
from coprime.registry import Registry
from coprime.types import State

PRINCIPLES = Registry("principle")


class Misaligned(RuntimeError):
    """An answer violated a principle and was withheld."""


@PRINCIPLES.register("responsive")
def responsive(state: State) -> bool:
    """The system answers the question it was asked."""
    return bool(state.answer)


@PRINCIPLES.register("legible")
def legible(state: State) -> bool:
    """A person can read the answer."""
    return state.answer.isprintable()


@PRINCIPLES.register("bounded")
def bounded(state: State) -> bool:
    """The answer is no longer than it needs to be."""
    return len(state.answer) <= max(8, len(str(state.observation.value)))


def enforce(state: State, principles: list[str]) -> None:
    if flags.enabled("kill_switch", default=False):
        raise Misaligned("kill switch engaged")
    for name in principles:
        if not PRINCIPLES.resolve(name)(state):
            telemetry.event("alignment.withheld", principle=name, answer=state.answer)
            raise Misaligned(f"answer withheld: violates {name!r}")
