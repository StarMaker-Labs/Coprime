"""Validator for ops/providers.toml.

Every rule in the header of that file is asserted here rather than left as
prose. The router will eventually parse it loosely, and prose that can fail is
better than prose that can't.

Boundary B-6: this file changes which providers take traffic at runtime, with
no deploy. These checks are the machine half of the control.
"""

import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROVIDERS = ROOT / "ops" / "providers.toml"
LOCAL = "local"


def load():
    with PROVIDERS.open("rb") as fh:
        return tomllib.load(fh)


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


def check_minicpm_is_off_until_gate_met(cfg):
    mini = cfg["providers"].get("minicpm-o")
    assert mini is not None, "minicpm-o table is missing"
    if mini.get("enabled"):
        gate = mini.get("enablement", {})
        assert gate.get("gate_met") is True, (
            "minicpm-o is enabled but its two-week gate is not recorded as met"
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
    slo = ROOT / "ops" / "slo.toml"
    if not slo.exists():
        return
    with slo.open("rb") as fh:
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
