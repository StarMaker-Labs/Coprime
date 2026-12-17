"""One registry pattern for providers, agents, modalities and principles."""
from __future__ import annotations


class Registry:
    def __init__(self, kind: str):
        self.kind = kind
        self._entries: dict = {}

    def register(self, name):
        def decorate(entry):
            if name in self._entries:
                raise KeyError(f"{self.kind} {name!r} is already registered")
            self._entries[name] = entry
            return entry
        return decorate

    def resolve(self, name):
        try:
            return self._entries[name]
        except KeyError:
            known = ", ".join(map(str, self._entries)) or "none"
            raise KeyError(f"unknown {self.kind} {name!r} (registered: {known})") from None

    def names(self) -> list:
        return list(self._entries)
