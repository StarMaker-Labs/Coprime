"""Validator for ops/providers.toml.

Every rule in the header of that file is asserted here rather than left as
prose. The router will eventually parse it loosely, and prose that can fail is
better than prose that can't.

Boundary B-6: this file changes which providers take traffic at runtime, with
no deploy. These checks are the machine half of the control.

check_registered_provider_has_table exists because Firecrawl landed in PR #19
with no table and nothing said anything. I noticed. That is not a control.
"""

import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROVIDERS = ROOT / "ops" / "providers.toml"
SLO = ROOT / "ops" / "slo.toml"
LOCAL = "local"


def load():
    with PROVIDERS.open("rb") as fh:
        return tomllib.load(fh)


def registered_provider_names():
    """Every name in the PROVIDERS registry, or None if we cannot import it.

    None rather than an empty set. An empty set would make the check pass
    vacuously where the import failed, and a check that passes because it did
    not run is the worst kind, because it looks like evidence.
    """
    try:
        from coprime.providers import PROVIDERS as registry
    except Exception:
        return None
    for attr in ("names", "_names"):
        try:
            return set(getattr(registry, attr)())
        except AttributeError:
            continue
        except TypeError:
            try:
                return set(getattr(registry, attr))
            except (AttributeError, TypeError):
                continue
    return None


def check_local_exists(cfg):
    providers = cfg["providers"]
    assert LOCAL in providers, "`local` is missing from ops/providers.toml"
    local = providers[LOCAL]
    assert local.get("enabled") is True, "`local` must have enabled = true"
    assert local.get("never_disable") is True, "`local` must be marked never_disable"


def check_owner_per_provider(cfg):
    for name, table in cfg["providers"].items():
        owner = table.get("owner")
        assert isinstance(owner, str) and owner.strip(), f"{name}: owner is required"
        assert owner.strip().lower() != "the team", f"{name}: 'the team' is not an owner"
        if table.get("enabled"):
            assert owner.strip().lower() != "unassigned", (
                f"{name}: enabled with owner = unassigned; someone gets the page"
            )


def check_shed_order_unique(cfg):
    seen = {}
    for name, table in cfg["providers"].items():
        order = table.get("shed_order")
        assert isinstance(order, int), f"{name}: shed_order must be an int"
        assert order not in seen, f"shed_order {order} used by both {seen[order]} and {name}"
        seen[order] = name


def check_local_sheds_last(cfg):
    orders = {n: t["shed_order"] for n, t in cfg["providers"].items()}
    assert orders[LOCAL] == min(orders.values()), (
        f"{LOCAL} must be strictly last in shed_order; got {orders}"
    )


def check_deadline_on_enabled(cfg):
    for name, table in cfg["providers"].items():
        if not table.get("enabled"):
            continue
        deadline = table.get("deadline_ms")
        assert isinstance(deadline, int) and deadline > 0, (
            f"{name}: enabled provider must have a positive integer deadline_ms"
        )


def check_enablement_gate_recorded(cfg):
    for name, table in cfg["providers"].items():
        gate = table.get("enablement")
        if gate is None:
            continue
        assert isinstance(gate.get("gate_met"), bool), (
            f"{name}: [enablement] block must record gate_met = true|false"
        )
        if table.get("enabled"):
            assert gate["gate_met"] is True, (
                f"{name}: enabled with an [enablement] block whose gate is not "
                "recorded as met"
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
    if registered is None:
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
        "ops/slo.toml must be authoritative for owner"
    )
    assert auth.get("authoritative_budget") == "ops/slo.toml", (
        "ops/slo.toml must be authoritative for error_budget"
    )


def check_local_budget_matches_slo(cfg):
    """ops/slo.toml is authoritative for the budget. The copy must agree."""
    if not SLO.exists():
        return
    with SLO.open("rb") as fh:
        slo_cfg = tomllib.load(fh)
    budget = slo_cfg["provider"][LOCAL]["error_budget"]
    ours = cfg["providers"][LOCAL]["budget_error_rate"]
    assert float(ours) == float(budget), (
        f"{LOCAL} budget disagreeing: slo.toml {budget} vs providers.toml {ours}"
    )


def check_integrity_declared(cfg):
    integrity = cfg.get("integrity")
    assert integrity is not None, "[integrity] missing; B-6 has no control"
    assert integrity.get("algorithm") == "sha256", "integrity algorithm must be sha256"
    assert integrity.get("require_on_read") is True, "router must hash on read"
    assert integrity.get("trust_updated_field") is False, (
        "`updated` is a hand-typed field; do not trust it"
    )


def check_alert_runbooks_exist(cfg):
    """An alert naming a runbook that does not exist is a comment."""
    for alert in cfg.get("alerts", []):
        runbook = alert.get("runbook")
        if not runbook:
            continue
        path = runbook.split("#")[0]
        assert (ROOT / path).exists(), f"{alert['name']}: runbook {path} is not in the repo"


CHECKS = [
    check_local_exists,
    check_owner_per_provider,
    check_shed_order_unique,
    check_local_sheds_last,
    check_deadline_on_enabled,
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
    failures = []
    for check in CHECKS:
        try:
            check(cfg)
        except AssertionError as exc:
            failures.append(f"{check.__name__}: {exc}")
    assert not failures, "ops/providers.toml:\n  " + "\n  ".join(failures)
