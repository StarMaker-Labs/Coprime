"""Omni-modal grounding. Every input, whatever its modality, resolves to a quantity."""
from __future__ import annotations

from coprime.registry import Registry
from coprime.types import Observation, State

MODALITIES = Registry("modality")


@MODALITIES.register(int)
def from_integer(raw: int) -> Observation:
    return Observation(raw)


@MODALITIES.register(str)
def from_text(raw: str) -> Observation:
    """Text that names a quantity becomes that quantity. Any other text is grounded by its length."""
    try:
        return Observation(int(raw.strip()), "text")
    except ValueError:
        return Observation(len(raw), "text")


def run(state: State, config: dict) -> None:
    state.observation = MODALITIES.resolve(type(state.raw))(state.raw)

# Planned modalities: image, audio, video, embedding, point cloud.
