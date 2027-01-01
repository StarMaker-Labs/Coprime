"""The inverse boundary assertion. Issue #22, issue #5, Amanda's point 4 on #25.

Mark's assertion in tests/test_providers_toml.py runs in one direction: every
*registered* provider has a table in `ops/providers.toml`. Nothing ran the other
way: every *module* in `coprime/providers/` is known to the supervision table,
has an owner, and has a gate in `flags.toml`. Those are different statements and
only one of them was checked, which is how #16 merged with no table and no owner
and the machine that should have gone red did not.

Class being closed: a module can exist in `coprime/providers/`, be imported, and
be routed by nothing that knows about it.

Fifteen lines of that turned out to be about thirty here, because the file is
the artifact and the artifact has to say why. The assertion itself is small.
"""
from __future__ import annotations

import importlib
import pathlib
import tomllib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROVIDERS_DIR = ROOT / "coprime" / "providers"
PROVIDERS_TOML = ROOT / "ops" / "providers.toml"
FLAGS_TOML = ROOT / "flags.toml"

# Not providers. Nothing to supervise, nothing to gate.
EXCLUDED = frozenset({"__init__.py", "_template.py", "base.py"})

# The map the class needs: module -> provider name in ops/providers.toml. A
# module whose name does not appear here fails the first test below, so a new
# provider cannot land without adding itself to this map in the same PR. That is
# the point — it is the one line a human writes, and it is the line the machine
# then checks everything else against.
INVENTORY = {
    "agnes": "agnes-3.1-pro",
    "agnes_flash": "agnes-3.1-flash",
    "firecrawl": "firecrawl",
    "local": "local",
    "minicpm": "minicpm-o",
}


def _modules() -> list[str]:
    return sorted(path.stem for path in PROVIDERS_DIR.glob("*.py") if path.name not in EXCLUDED)


def _load(path: pathlib.Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _mentions(node, flag: str) -> bool:
    """Shape-agnostic: is this flag name anywhere in flags.toml?

    Deliberately loose. `flags.toml` is free to grow tables, lists and aliases
    and this assertion should not care about its shape — it cares that the flag a
    provider routes on is declared in a gate file rather than only in code.
    """
    if isinstance(node, dict):
        return flag in node or any(_mentions(value, flag) for value in node.values())
    if isinstance(node, list):
        return flag in node or any(_mentions(value, flag) for value in node)
    return node == flag


def test_inventory_names_every_module() -> None:
    """Nothing lands in coprime/providers/ without declaring itself here."""
    assert set(_modules()) == set(INVENTORY), (
        "coprime/providers/ and the inventory disagree. A module with no entry "
        "is a boundary nobody assessed (#22); an entry with no module is a "
        "provider we think we supervise."
    )


def test_every_module_has_a_supervision_table() -> None:
    providers = _load(PROVIDERS_TOML)["providers"]
    for module, name in INVENTORY.items():
        assert name in providers, (
            f"module {module!r} registers {name!r} but providers.toml has no "
            f"[providers.{name}] table — B-2: imported and run by nothing that "
            "knows about it"
        )


def test_every_table_has_exactly_one_owner() -> None:
    providers = _load(PROVIDERS_TOML)["providers"]
    for module, name in INVENTORY.items():
        table = providers.get(name)
        assert table is not None, f"{name!r}: no table to own"
        owner = table.get("owner")
        assert isinstance(owner, str) and owner, f"provider {name!r} has no owner"
        assert owner != "the team", f"provider {name!r}: 'the team' is not an owner"


def test_every_provider_declares_a_gate_in_flags_toml() -> None:
    flags = _load(FLAGS_TOML)
    for module, name in INVENTORY.items():
        provider_module = importlib.import_module(f"coprime.providers.{module}")
        flag = getattr(provider_module, "FLAG", None)
        if flag is None:
            # No flag, no gate to check: the module is not switchable. Recorded
            # here so this is a decision and not an oversight.
            continue
        assert _mentions(flags, flag), (
            f"provider {name!r} routes on flag {flag!r} and {flag!r} appears "
            "nowhere in flags.toml — an ungated provider is switched on by a "
            "merge"
        )


def test_pro_deadline_matches_the_supervision_table() -> None:
    """Pro carries REQUEST_TIMEOUT_S in code and deadline_ms in the table. One
    fact, two places, asserted — the same test Flash shipped with in #23."""
    agnes = importlib.import_module("coprime.providers.agnes")
    table = _load(PROVIDERS_TOML)["providers"]["agnes-3.1-pro"]
    assert table["deadline_ms"] == agnes.REQUEST_TIMEOUT_S * 1000
    # `retries` is retries *after* the first attempt, so one attempt is 0. Same
    # convention as the Flash table, asserted the same way.
    assert agnes.MAX_ATTEMPTS == 1
    assert table["retries"] == agnes.MAX_ATTEMPTS - 1 == 0


def test_pro_boundary_is_declared_like_flash() -> None:
    """#22's fix list, as assertions instead of prose. Both providers must
    declare supervision at module scope; neither takes a module name from
    config, an env var, or a request body."""
    agnes = importlib.import_module("coprime.providers.agnes")
    flash = importlib.import_module("coprime.providers.agnes_flash")
    for provider in (agnes, flash):
        assert provider.MAX_ATTEMPTS == 1
        assert provider.DEADLINE_MS == provider.REQUEST_TIMEOUT_S * 1000
        declared = {name for name, _ in provider._RUNTIMES}
        assert declared == {"agnes_runtime", "transformers_plugin"}, (
            "the runtime allowlist drifted: a runtime name outside this set is "
            "a dynamic import with no declared edge"
        )
