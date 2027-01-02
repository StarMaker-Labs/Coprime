"""Agnes-3.1-Pro against its own tier: the family tests.

Yvan's three items on #28, as assertions. Pro got the Flash treatment in
`coprime/providers/agnes.py` and this file is what stops the treatment being a
comment:

1. equal `_RUNTIMES` tables — or comments that agree with the code;
2. `REQUEST_TIMEOUT_S` / `MAX_ATTEMPTS` / `DEADLINE_MS` declared in the provider
   and pinned to `ops/providers.toml`;
3. tag-block stripping in Pro, before the token estimate, with the count emitted.

These live here rather than in `test_agnes_flash_provider.py` or
`test_provider_inventory.py` on purpose. The inventory file asks "is every module
supervised?" and the Flash file asks "does Flash supervise itself?"; both are
single-provider questions. A tier is a claim about two providers being the same
provider, so it needs its own file, and it is the file that fails when one tier
drifts from the other.
"""
from __future__ import annotations

import pathlib
import tomllib

from coprime.providers import agnes, agnes_flash
from coprime.providers.agnes import AgnesProvider, AgnesUnavailable

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROVIDERS_TOML = ROOT / "ops" / "providers.toml"

TAG_BLOCK = "\U000e0041"  # one Tags-block code point, not a whole payload


class StubObservation:
    """Just the attributes the provider actually reads."""

    def __init__(self, value: str, modality: str | None = None):
        self.value = value
        if modality is not None:
            self.modality = modality


def _table(name: str) -> dict:
    with PROVIDERS_TOML.open("rb") as fh:
        return tomllib.load(fh)["providers"][name]


# 1. The runtime allowlist ---------------------------------------------------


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


# 2. Supervision -------------------------------------------------------------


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


# 3. Tag blocks --------------------------------------------------------------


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
    for name in (
        "COPRIME_AGNES_URL",
        "COPRIME_AGNES_WEIGHTS",
        "COPRIME_AGNES_SHARDS_DIR",
    ):
        monkeypatch.delenv(name, raising=False)
    assert AgnesProvider().available() is False
    try:
        agnes.plan_request(StubObservation("42", modality="text"), None)
    except AgnesUnavailable:
        pass
    else:  # pragma: no cover
        raise AssertionError("plan_request should raise before a socket opens")
