"""Copy this file to add a provider. 🚀

1. cp _template.py my_provider.py
2. fill in the three TODOs
3. add "my_provider" to `providers` in pipeline.toml, before "local"

If your provider is unavailable or raises, the omni router falls through to the next
one, so it is always safe to add more.
"""
from __future__ import annotations

from coprime.providers.base import PROVIDERS, Provider
from coprime.types import Observation


@PROVIDERS.register("template")  # TODO: your provider's name
class TemplateProvider(Provider):
    name = "template"
    capabilities = frozenset({"integer"})  # TODO: add "image", "audio", "video", ...

    def available(self) -> bool:
        return False  # TODO: check for a key, a socket, a model file

    def infer(self, observation: Observation) -> str:
        raise NotImplementedError
