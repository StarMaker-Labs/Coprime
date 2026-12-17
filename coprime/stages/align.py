"""The last stage. Nothing after this point may change an answer."""
from __future__ import annotations

from coprime.alignment import enforce
from coprime.types import State


def run(state: State, config: dict) -> None:
    enforce(state, config.get("principles", []))
