"""Feature flags, loaded once from flags.toml."""
from __future__ import annotations

import tomllib
from functools import cache
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "flags.toml"


@cache
def _load() -> dict:
    return tomllib.loads(PATH.read_text()) if PATH.exists() else {}


def enabled(name: str, default: bool = True) -> bool:
    """Unknown flags are on by default, so nothing new ships dark by accident."""
    return bool(_load().get(name, default))
