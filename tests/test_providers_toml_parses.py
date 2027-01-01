"""ops/providers.toml must parse. 🔒

From Mark, on PR #19:

    The file being unparseable and the file being absent look identical from
    every metric we export.

The `[alerts]` block in that file was written as a list of `- name:` items under
a table, which is not TOML, and it had not parsed since the day it was written.
Nothing loaded the file, so `providers_config_digest` was a field nobody checked
and `check_alert_runbooks_exist` never ran. A file that does not parse and a file
that is not there are the same event from the outside, so the cheapest possible
assertion is the one that loads it.

No mocks, no fixtures, no network. This test is a test that the file is a file.
"""
from __future__ import annotations

import pathlib
import tomllib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "ops" / "providers.toml"


def _read() -> dict:
    with CONFIG.open("rb") as handle:
        return tomllib.load(handle)


class TestItParses:
    def test_ops_providers_toml_is_valid_toml(self):
        assert CONFIG.is_file(), f"{CONFIG} is missing; B-6 has no config"
        assert isinstance(_read(), dict)

    def test_it_is_a_dict_and_not_a_list(self):
        # A table written as a sequence of items is the exact shape that broke.
        assert isinstance(_read(), dict)


class TestShape:
    def test_schema_and_updated(self):
        config = _read()
        assert config["schema"] == 1
        assert isinstance(config["updated"], str)

    def test_authority_points_at_both_files(self):
        authority = _read()["authority"]
        assert authority["authoritative_operational"] == "ops/providers.toml"
        assert authority["authoritative_owner"] == "ops/slo.toml"

    def test_local_exists_and_is_never_disabled(self):
        local = _read()["providers"]["local"]
        assert local["enabled"] is True
        assert local["never_disable"] is True

    def test_every_provider_has_one_owner(self):
        for name, table in _read()["providers"].items():
            assert table.get("owner"), f"providers.{name} has no owner"

    def test_shed_order_is_unique(self):
        seen: dict[int, str] = {}
        for name, table in _read()["providers"].items():
            order = table["shed_order"]
            assert order not in seen, f"{name} and {seen[order]} share shed_order {order}"
            seen[order] = name

    def test_local_sheds_last(self):
        orders = {
            name: table["shed_order"] for name, table in _read()["providers"].items()
        }
        assert orders["local"] == min(orders.values())

    def test_an_enabled_provider_with_a_gate_records_it(self):
        for name, table in _read()["providers"].items():
            gate = table.get("enablement")
            if gate is None or not table["enabled"]:
                continue
            assert gate["gate_met"] is True, (
                f"providers.{name} is enabled but its gate is not recorded as met"
            )


class TestAlerts:
    """Alerts are an array of tables. `[[alerts]]`, not `[alerts]` plus items."""

    def test_alerts_is_a_list(self):
        alerts = _read()["alerts"]
        assert isinstance(alerts, list)
        assert alerts, "no alerts defined"

    def test_every_alert_has_a_name_expr_and_severity(self):
        for alert in _read()["alerts"]:
            assert isinstance(alert, dict)
            assert alert["name"], "unnamed alert"
            assert alert["expr"], f"{alert['name']} has no expr"
            assert alert["severity"] in {"page", "ticket"}

    def test_alert_names_are_unique(self):
        names = [alert["name"] for alert in _read()["alerts"]]
        assert len(names) == len(set(names))

    @pytest.mark.parametrize(
        "alert", [pytest.param(a, id=a["name"]) for a in _read()["alerts"]]
    )
    def test_runbook_files_exist(self, alert):
        runbook = alert.get("runbook")
        if not runbook:
            pytest.skip("alert carries notes instead of a runbook")
        path, _, _ = runbook.partition("#")
        assert (ROOT / path).is_file(), f"{alert['name']} points at a missing runbook: {path}"


class TestFirecrawl:
    """PR #19's table, asserted rather than described."""

    def test_firecrawl_is_registered_and_disabled(self):
        table = _read()["providers"]["firecrawl"]
        assert table["enabled"] is False
        assert table["owner"] == "rory.matsuda"

    def test_one_scrape_one_attempt(self):
        # deadline_ms bounds one infer() call. A retry doubles what the router
        # waits for context that is not the answer.
        table = _read()["providers"]["firecrawl"]
        assert table["retries"] == 0
        assert table["deadline_ms"] == 20000

    def test_enablement_gate_exists(self):
        gate = _read()["providers"]["firecrawl"]["enablement"]
        assert gate["gate_met"] is False
        assert gate["gate_window_days"] == 14

    def test_it_sheds_ahead_of_local(self):
        providers = _read()["providers"]
        firecrawl = providers["firecrawl"]["shed_order"]
        assert firecrawl > providers["local"]["shed_order"]
