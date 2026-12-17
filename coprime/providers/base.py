"""The provider contract. Anything that can answer an Observation can be a provider."""
from __future__ import annotations

from abc import ABC, abstractmethod

from coprime.registry import Registry
from coprime.types import Observation

PROVIDERS = Registry("provider")


class Provider(ABC):
    name: str = "unnamed"
    capabilities: frozenset[str] = frozenset({"integer"})

    def available(self) -> bool:
        """Cheap readiness check. Return False to be skipped by the router."""
        return True

    @abstractmethod
    def infer(self, observation: Observation) -> str:
        """Return the answer for one observation."""
