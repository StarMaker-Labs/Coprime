"""The vocabulary every layer of the system shares."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Observation:
    """A grounded input. Whatever the modality, perception ends in a quantity."""

    value: int
    modality: str = "integer"


@dataclass(frozen=True)
class Thought:
    """One agent's proposed answer, and how strongly it is held."""

    agent: str
    content: str
    confidence: float = 1.0


@dataclass
class State:
    """Everything the system knows about one question while it is thinking."""

    raw: Any
    observation: Observation | None = None
    thoughts: list[Thought] = field(default_factory=list)
    answer: str | None = None
