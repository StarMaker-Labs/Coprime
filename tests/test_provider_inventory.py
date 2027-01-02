"""The omni boundary from both ends: the inventory, and the Agnes family.

**Part 1 — the inverse boundary assertion.** Issue #22, issue #5, Amanda's point
4 on #25. Mark's assertion in tests/test_providers_toml.py runs in one direction:
every *registered* provider has a table in `ops/providers.toml`. Nothing ran the
other way: every *module* in `coprime/providers/` is known to the supervision
table, has an owner, and has a gate in `flags.toml`. Those are different
statements and only one of them was checked, which is how #16 merged with no
table and no owner and the machine that should have gone red did not.

Class being closed: a module can exist in `coprime/providers/`, be imported, and
be routed by nothing that knows about it. Rev 4 adds the third direction, because
rev 3 of this PR found a fourth: a module can fail to import, be filed in
`DEGRADED`, and be routed by nothing that knows about *that* — conformance green,
the provider gone. `test_no_provider_module_is_degraded` is that reader.

**Part 2 — the two Agnes tiers against each other.** Yvan's three items on #28,
as assertions, because Pro got the Flash treatment in `coprime/providers/agnes.py`
and this is what stops that being a comment:

1. equal `_RUNTIMES` tables — or comments that agree with the code;
2. `REQUEST_TIMEOUT_S` / `MAX_ATTEMPTS` / `DEADLINE_MS` declared in the provider
   and pinned to `ops/providers.toml`;
3. tag-block stripping in Pro, before the token estimate, with the count emitted.

Two halves, one file, and here is the reason rather than a shrug. Rev 3 needed a
fifth slot, and the alternatives to folding were dropping one of three: the
inventory, the family tests, or the metric. The metric is the one that goes, to
its own PR, because it is a metric and it wants company — Ines's §2 latency
headroom table lands with it. These two halves stayed together because they are
one statement read from the two ends that carry the risk: does every module
declare itself, and when two tiers declare the same thing, is it the same thing.

Ines's point 1 on #28 is not answered by this file. The inverse map
`B^-1(observed)` recovers a *set* of admissible declarations, not a point, and
membership is the cheap half of that. The measurement half — coverage of the
admissible-declaration set per provider, and risk-cover as the threshold moves —
is `evals/boundary_coverage.py`, and it is the reason for the follow-up PR.
"""
from __future__ import annotations

import importlib
import pathlib
import tomllib

from coprime.providers import DEGRADED, PROVIDERS, agnes, agnes_flash
from coprime.providers.agnes import AgnesProvider, AgnesUnavailable

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROVIDERS_DIR = ROOT / "coprime" / "providers"
PROVIDERS_TOML = ROOT / "ops" / "providers.toml"
FLAGS_TOML = ROOT / "flags.toml"

# Part 1. Not providers. Nothing to supervise, nothing to gate.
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

TAG_BLOCK = "\U000e0041"  # one Tags-block code point, not a whole payload


class StubObservation:
    """Just the attributes the provider actually reads."""

    def __init__(self, value: str, modality: str | None = None):
        self.value = value
        if modality is not None:
            self.modality = modality


def _load(path: pathlib.Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _modules() -> list[str]:
    return sorted(path.stem for path in PROVIDERS_DIR.glob("*.py") if path.name not in EXCLUDED)


def _table(name: str) -> dict:
    return _load(PROVIDERS_TOML)["providers"][name]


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


# Part 1 — the inventory: module -> table -> gate --------------------------------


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


def test_no_provider_module_is_degraded() -> None:
    """`coprime/providers/__init__.py` catches every import error and files it in
    DEGRADED, which is why rev 3 of #28 could ship a module that did not import:
    the router walked on, conformance stayed green, and the only reader of the
    failure was a dict nobody read. This test is that reader."""
    assert DEGRADED == {}, f"provider modules failed to import: {DEGRADED}"


def test_the_model_facts_are_the_ones_the_doc_page_quotes() -> None:
    """`docs/omni/agnes.md` quotes 512 experts, top-10 and 8.3B active. Rev 3
    renamed this block mid-rewrite and turned 512 into 64 without noticing it was
    editing a number a doc page repeats. Pro's facts are not Flash's, so the
    assertion is that these are Pro's — and that the provider is registered."""
    assert agnes.EXPERTS_TOTAL == 512
    assert agnes.EXPERTS_ROUTED == 10
    assert agnes.ACTIVE_PARAMS_B == 8.3
    assert PROVIDERS.resolve(agnes.NAME) is not None


# Part 2 — the family: two tiers, one declaration -------------------------------

# The allowlist rule, written down next to the assertion rather than in a comment
# somebody scrolls past:
#   1. equal as ordered tuples, not sets — an append changes worst-case latency,
#      so an append is argued for in a diff;
#   2. when Pro's real entry point is known it goes into both tables, same PR;
#   3. if the two genuinely diverge, the assertion is deleted in that PR with a
#      sentence saying why — not loosened to a set, which is the version where
#      nobody remembers.


def test_the_two_runtime_tables_are_the_same_table() -> None:
    """Both tiers declare the same closed allowlist, in the same order, and the
    comment in both files says so. This is the test that makes that sentence
    checkable instead of aspirational: if either table grows an entry the other
    does not have, one of the two comments is lying and this goes red."""
    assert agnes._RUNTIMES == agnes_flash._RUNTIMES
    assert {name for name, _ in agnes._RUNTIMES} == {"agnes_runtime", "transformers_plugin"}


def test_the_runtime_tables_are_closed_and_unique() -> None:
    for provider in (agnes, agnes_flash):
        names = [module_name for module_name, _ in provider._RUNTIMES]
        assert names
        assert len(names) == len(set(names))
        assert all(isinstance(name, str) and name for name in names)
        assert all(isinstance(entry, str) and entry for _, entry in provider._RUNTIMES)


def test_no_bare_vllm_entry() -> None:
    """Bare `vllm` has no module-level `chat`, so it would import the whole serving
    stack at request time and then fall through to the next entry anyway."""
    for provider in (agnes, agnes_flash):
        assert "vllm" not in [name for name, _ in provider._RUNTIMES]


def test_no_guessed_module_name() -> None:
    """`("agnes", "chat")` was a placeholder that happened to import, not a vendor
    plugin. A name in this table has to be a name somebody ships."""
    assert "agnes" not in [name for name, _ in agnes._RUNTIMES]


def test_pro_deadline_matches_the_supervision_table() -> None:
    """`ops/providers.toml` is authoritative for deadline_ms and retries, so the
    two copies have to agree or the router bounds a call the provider thinks is
    still running. Same shape as Flash's deadline test."""
    table = _table("agnes-3.1-pro")
    assert table["deadline_ms"] == agnes.DEADLINE_MS
    assert agnes.DEADLINE_MS == agnes.REQUEST_TIMEOUT_S * 1000
    assert table["retries"] == agnes.MAX_ATTEMPTS - 1 == 0
    assert agnes.MAX_ATTEMPTS == 1


def test_pro_one_attempt_is_the_worst_case() -> None:
    """Pro is the tier Flash falls through *to*. If it retries, the worst case on
    the router's clock is two deadlines stacked in the chain."""
    assert agnes.DEADLINE_MS == 300_000


def test_pro_declares_its_boundary_at_module_scope() -> None:
    """#22's fix list, as assertions instead of prose. Neither tier takes a module
    name from config, an env var, or a request body."""
    for provider in (agnes, agnes_flash):
        assert provider.FLAG
        assert provider.MAX_ATTEMPTS == 1
        assert provider.DEADLINE_MS == provider.REQUEST_TIMEOUT_S * 1000
        assert provider._RUNTIMES
        assert isinstance(provider.OMNI_MODALITIES, frozenset) and provider.OMNI_MODALITIES


def test_pro_is_registered_under_the_name_the_table_owns() -> None:
    assert "agnes-3.1-pro" in agnes.PROVIDERS.names()
    assert _table("agnes-3.1-pro")["owner"] == "rory.matsuda"


def test_pro_strips_tag_blocks_and_counts_them() -> None:
    dirty = f"the bequest motive{TAG_BLOCK} and that is all{TAG_BLOCK}"
    clean, removed = agnes.strip_tag_blocks(dirty)
    assert removed == 2
    assert TAG_BLOCK not in clean
    assert clean == "the bequest motive and that is all"


def test_pro_carries_the_clean_text_and_the_count() -> None:
    obs = StubObservation(f"a number{TAG_BLOCK}{TAG_BLOCK}: 42", modality="text")
    request = agnes.plan_request(obs, "http://localhost:8001/chat")
    assert request["tagblocks_removed"] == 2
    assert request["observation"] == "a number: 42"
    assert obs.value.count(TAG_BLOCK) == 2  # the caller's copy is not mutated


def test_strip_happens_before_the_budget_is_measured() -> None:
    """The policy question, in one test. Pro used to estimate on the raw string, so
    a payload padded with invisible code points could be routed down a tier on the
    strength of characters it was about to lose. The estimate now reads the clean
    length, and `context_policy` follows the clean one."""
    dirty = "x" * (agnes.CONTEXT_BUDGET_TOKENS * agnes.ROUGH_CHARS_PER_TOKEN) + TAG_BLOCK * 8
    request = agnes.plan_request(StubObservation(dirty, modality="text"), "http://localhost:8001/chat")
    assert request["tagblocks_removed"] == 8
    assert request["context_policy"] == "native"
    assert agnes._token_estimate(request["observation"]) <= agnes.CONTEXT_BUDGET_TOKENS


def test_tag_block_range_is_the_tags_block_and_not_private_use() -> None:
    for provider in (agnes, agnes_flash):
        assert provider._TAG_BLOCK_FIRST == 0xE0000
        assert provider._TAG_BLOCK_LAST == 0xE007F
        # A private-use code point adjacent to the range must survive: planes 15 and
        # 16 are somebody's font, not a prompt injection.
        clean, removed = provider.strip_tag_blocks("\U000e00ff\U000f0000\U000e007f")
        assert removed == 1
        assert clean == "\U000e00ff\U000f0000"


def test_unavailable_without_an_endpoint(monkeypatch) -> None:
    for name in ("COPRIME_AGNES_URL", "COPRIME_AGNES_WEIGHTS", "COPRIME_AGNES_SHARDS_DIR"):
        monkeypatch.delenv(name, raising=False)
    assert AgnesProvider().available() is False
    try:
        agnes.plan_request(StubObservation("42", modality="text"), None)
    except AgnesUnavailable:
        pass
    else:  # pragma: no cover
        raise AssertionError("plan_request should raise before a socket opens")
