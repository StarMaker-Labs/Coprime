"""On-device inference over the periodic basis. Zero network, zero dependencies."""
from __future__ import annotations

from coprime.basis import realize
from coprime.providers.base import PROVIDERS, Provider
from coprime.types import Observation


@PROVIDERS.register("local")
class LocalProvider(Provider):
    name = "local"

    def infer(self, observation: Observation) -> str:
        return realize(observation.value)
