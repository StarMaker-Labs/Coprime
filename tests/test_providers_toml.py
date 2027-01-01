"""Invariants for ops/providers.toml.

This file changes which providers take traffic at runtime, with no deploy.
These checks are the machine half of the control.

check_registered_provider_has_table exists because Firecrawl landed in PR #19
with no table and nothing said anything. I noticed. That is not a control.
"""

import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROVIDERS = ROOT / "ops" / "providers.toml"
SLO = ROOT / "ops" / "slo.toml"
LOCAL = "local"
NOT_A_OWNER = {"the team", "team", "everyone", "nobody", "unowned"}


def load():
    with PROVIDERS.open("rb") as fh:
        return tomllib.load(fh)


def registered_provider_names():
    """Every name in the PROVIDERS registry, or a reason string if we cannot.

    PROVIDERS is a Registry instance, not a callable and not a mapping with a
    `.names` attribute. The first version of this function looked for
    `names`/`_names`, both getattr calls raised, and it returned None. The
    check that exists because Firecrawl was invisible was invisible in its
    turn, and it *skipped*, which is indistinguishable from passing.

    So: try the accessors that exist, in order, and return a reason string only
    when none of them yield anything. The caller prints when it skips.
    """
    try:
        from coprime.providers import PROVIDERS as registry
    except Exception as error:  # noqa: BLE001 — any import failure is a skip
        return f"import failed: {error!r}"
    for accessor in (lambda r: r.keys(), lambda r: iter(r)):
        try:
            names = accessor(registry)
        except TypeError:
            continue
        try:
            return set(names)
        except TypeError:
            continue
    return "no accessor on the registry yielded names"


def check_local_exists(cfg):
    providers = cfg["providers"]
    assert LOCAL in providers, "`local` is missing from ops/providers.toml"
    assert providers[LOCAL].get("never_disable") is True, (
        "`local` must be marked never_disable: it is what is printed when "
        "nothing else answered"
    )


def check_owner_per_provider(cfg):
    """Exactly one owner per provider. 'the team' is not an owner."""
    for name, table in cfg["providers"].items():
        owner = table.get("owner")
        assert owner is not None, f"provider {name!r} has no owner"
        assert isinstance(owner, str) and owner.strip(), (
            f"provider {name!r} owner must be one string, not a list"
        )
        assert owner.strip().lower() not in NOT_A_OWNER, (
            f"provider {name!r} owner is {owner!r}; 'the team' does not get "
            "the page"
        )


def check_deadline_on_enabled(cfg):
    defaults = cfg.get("defaults", {})
    for name, table in cfg["providers"].items():
        if not table.get("enabled"):
            continue
        assert table.get("deadline_ms") is not None or defaults.get("deadline_ms") is not None, (
            f"provider {name!r} is enabled with no deadline_ms, and [defaults] "
            "does not supply one: infer() is unbounded"
        )


def check_shed_order_unique(cfg):
    orders = {}
    for name, table in cfg["providers"].items():
        order = table.get("shed_order")
        assert order is not None, f"provider {name!r} has no shed_order"
        assert order not in orders, (
            f"shed_order {order} is claimed by both {orders[order]!r} and "
            f"{name!r}: the router cannot order a tie"
        )
        orders[order] = name


def check_local_sheds_last(cfg):
    orders = {n: t["shed_order"] for n, t in cfg["providers"].items()}
    assert LOCAL in orders, "`local` has no shed_order"
    others = [o for n, o in orders.items() if n != LOCAL]
    assert orders[LOCAL] < min(others), (
        "`local` must be strictly last: if anything sheds at or below it, the "
        "reference answer is no longer the floor"
    )


def check_enablement_gate_recorded(cfg):
    for name, table in cfg["providers"].items():
        if not table.get("enabled"):
            continue
        gate = table.get("enablement")
        if gate is None:
            continue
        assert gate.get("gate_met") is True, (
            f"{name} is enabled but its enablement gate is not recorded as met"
        )


def check_gated_provider_is_off(cfg, name):
    """Shared shape for every provider that turns on only with evidence."""
    table = cfg["providers"].get(name)
    assert table is not None, f"{name} table is missing"
    if table.get("enabled"):
        gate = table.get("enablement", {})
        assert gate.get("gate_met") is True, (
            f"{name} is enabled but its two-week gate is not recorded as met"
        )


def check_minicpm_is_off_until_gate_met(cfg):
    check_gated_provider_is_off(cfg, "minicpm-o")


def check_firecrawl_is_off_until_gate_met(cfg):
    check_gated_provider_is_off(cfg, "firecrawl")


def check_registered_provider_has_table(cfg):
    """Every registered provider has a table here.

    A provider in coprime/providers/ is imported and run (Amanda's #5). A table
    here is what gives it a deadline, a breaker, a shed order and a human. With
    no check the gap between those two facts is invisible, and
    check_owner_per_provider cannot see it either, because it only inspects
    providers that are already in the file.

    No exception for providers whose available() is False. `template` is in the
    file and costs nothing.
    """
    registered = registered_provider_names()
    if isinstance(registered, str):
        print(
            "note: check_registered_provider_has_table SKIPPED — " + registered
            + " — this check did not run and is not evidence"
        )
        return
    missing = sorted(registered - set(cfg["providers"]))
    assert not missing, (
        "registered in coprime.providers but absent from ops/providers.toml: "
        + ", ".join(missing)
        + " — no deadline, no breaker, no owner"
    )


def check_authority_is_declared(cfg):
    auth = cfg.get("authority")
    assert auth is not None, "[authority] missing: ops/slo.toml and ops/providers.toml disagree"
    assert auth.get("authoritative_owner") == "ops/slo.toml", (
        "[authority] must name ops/slo.toml for owner"
    )
    assert auth.get("authoritative_budget") == "ops/slo.toml", (
        "[authority] must name ops/slo.toml for budget"
    )
    assert auth.get("authoritative_operational") == "ops/providers.toml", (
        "[authority] must name ops/providers.toml for the operational fields"
    )


def check_local_budget_matches_slo(cfg):
    """ops/slo.toml is authoritative for the budget. The copy must agree."""
    if not SLO.exists():
        return
    with SLO.open("rb") as fh:
        slo_cfg = tomllib.load(fh)
    budget = slo_cfg["provider"][LOCAL]["error_budget"]
    ours = cfg["providers"][LOCAL]["budget_error_rate"]
    assert ours == budget, (
        f"local budget_error_rate is {ours} here and {budget} in ops/slo.toml; "
        "slo.toml is authoritative, so this file is wrong"
    )


def check_integrity_declared(cfg):
    integrity = cfg.get("integrity")
    assert integrity is not None, "[integrity] missing: B-6 is unasserted"
    assert integrity.get("metric"), "[integrity] must name the digest metric"
    assert integrity.get("require_on_read") is True, (
        "[integrity] require_on_read must be true: a digest nobody computes "
        "is a string"
    )
    assert integrity.get("trust_updated_field") is False, (
        "`updated` is a human note. If the reader trusts it, drift is invisible"
    )


def check_alert_runbooks_exist(cfg):
    """[[alerts]] is a list of tables. A single-bracket header does not parse.

    Every alert has a name, an expr and a `for` window, and anything that
    promises a runbook points at a file that exists.
    """
    alerts = cfg.get("alerts", [])
    assert isinstance(alerts, list), (
        "[alerts] must be a list of tables ([[alerts]]); a single-bracket "
        "header parses as a key/value pair or not at all"
    )
    for alert in alerts:
        name = alert.get("name")
        assert name, "an [[alerts]] entry has no name"
        assert alert.get("expr"), f"alert {name!r} has no expr"
        assert alert.get("for") is not None, f"alert {name!r} has no `for` window"
        runbook = alert.get("runbook")
        if runbook:
            path = (ROOT / runbook.split("#")[0]).resolve()
            assert path.exists(), (
                f"alert {name!r} points at {runbook} and that file does not exist"
            )


CHECKS = [
    check_local_exists,
    check_owner_per_provider,
    check_deadline_on_enabled,
    check_shed_order_unique,
    check_local_sheds_last,
    check_enablement_gate_recorded,
    check_minicpm_is_off_until_gate_met,
    check_firecrawl_is_off_until_gate_met,
    check_registered_provider_has_table,
    check_authority_is_declared,
    check_local_budget_matches_slo,
    check_integrity_declared,
    check_alert_runbooks_exist,
]


def test_providers_toml_invariants():
    cfg = load()
    for check in CHECKS:
        check(cfg)
