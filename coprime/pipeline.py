"""Orchestration: compiles pipeline.toml into something that can be asked a question."""
from __future__ import annotations

import importlib
import tomllib
from pathlib import Path
from typing import Any

from coprime import telemetry
from coprime.types import State

DEFAULT = Path(__file__).resolve().parent.parent / "pipeline.toml"


class Pipeline:
    def __init__(self, path: Path = DEFAULT):
        spec = tomllib.loads(Path(path).read_text())
        self.name = spec["pipeline"]["name"]
        self.stages = [(stage["use"], importlib.import_module(f"coprime.stages.{stage['use']}"), stage)
                       for stage in spec["stage"]]

    def execute(self, raw: Any) -> str:
        state = State(raw)
        for name, stage, config in self.stages:
            with telemetry.span(f"stage.{name}", pipeline=self.name):
                stage.run(state, config)
        return state.answer
