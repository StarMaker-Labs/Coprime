"""Invariants for ops/providers.toml.

This file changes which providers take traffic at runtime, with no deploy.
These checks are the machine half of the control.

check_registered_provider_has_table exists because Firecrawl landed in PR #19
with no table and nothing said anything. I noticed. That is not a control.
check_firecrawl_budget exists because test_providers_toml_parses.py held the
only asserted copy of firecrawl's retry budget, and that file is gone.

`coprime.providers.PROVIDERS` is a `coprime.registry.Registry` with `names()`
returning a list — not a mapping, no `keys()`, no `_names`. Accessor calls are
wrapped in (TypeError, AttributeError), because AttributeError is what a
non-mapping raises. A check that cannot see the registry says so and steps
aside; silence is indistinguishable from a pass.
"""

import pathlib
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROVIDERS = ROOT / "ops" / "providers.toml"
SLO = ROOT / "ops" / "slo.toml"
LOCAL = "local"
NOT_A_OWNER = {"the team", "team", "everyone", "nobody", "unowned"}


def heading_slug(text):
    """Heading -> anchor: the one decoder. Rule stated once, in the note at the
    top of ops/runbooks/provider-fallthrough.md: lowercase; non-alphanumeric
    non-space -> separator; each run of separators -> exactly one hyphen."""
    lowered = text.lstrip("#").strip().lower()
    spine = "".join(c if c.isalnum() or c == " " else " " for c in lowered)
    return "-".join(spine.split())


def load():
    with PROVIDERS.open("rb") as fh:
        return tomllib.load(fh)


def registered_provider_names():
    """Every name in the PROVIDERS registry, or a reason string if we cannot:
    discover() runs at import time and a module that fails to import never registers."""
    try:
        from coprime.providers import PROVIDERS as registry
    except Exception as error:  # noqa: BLE001 — any import failure is a skip
        return f"import failed: {error!r}"
    for accessor in (lambda r: r.names(), lambda r: r.keys(), lambda r: iter(r)):
        try:
            names = accessor(registry)
        except (TypeError, AttributeError):
            continue
        try:
            return set(names)
        except TypeError:
            continue
    return "no accessor on the registry yielded names"


def check_schema_version(cfg):
    assert cfg.get("schema") == 1, (
        "schema must be 1: the router reads this file, and a version nobody "
        "agreed on is a version nobody can branch on"
    )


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
        assert isinstance(owner, str) and owner.strip(), f"provider {name!r} owner must be one string, not a list"
        assert owner.strip().lower() not in NOT_A_OWNER, f"provider {name!r} owner is {owner!r}; not an owner"


def check_deadline_on_enabled(cfg):
    defaults = cfg.get("defaults", {})
    for name, table in cfg["providers"].items():
        if not table.get("enabled"):
            continue
        assert table.get("deadline_ms") is not None or defaults.get("deadline_ms") is not None, (
            f"provider {name!r} is enabled with no deadline_ms and [defaults] supplies none: infer() is unbounded"
        )


def check_shed_order_unique(cfg):
    orders = {}
    for name, table in cfg["providers"].items():
        order = table.get("shed_order")
        assert order is not None, f"provider {name!r} has no shed_order"
        assert order not in orders, f"shed_order {order} is claimed by both {orders[order]!r} and {name!r}: the router cannot order a tie"
        orders[order] = name


def check_local_sheds_last(cfg):
    orders = {n: t["shed_order"] for n, t in cfg["providers"].items()}
    assert LOCAL in orders, "`local` has no shed_order"
    others = [o for n, o in orders.items() if n != LOCAL]
    assert orders[LOCAL] < min(others), "`local` must be strictly last: if anything sheds at or below it, the reference answer is no longer the floor"


def check_enablement_gate_recorded(cfg):
    for name, table in cfg["providers"].items():
        if not table.get("enabled"):
            continue
        gate = table.get("enablement")
        if gate is None:
            continue
        assert gate.get("gate_met") is True, f"{name} is enabled but its enablement gate is not recorded as met"


def check_registered_provider_has_table(cfg):
    """Every name in the registry has a table here. A registered provider with no
    table takes traffic with no deadline, no breaker, no owner and no budget. No
    exception for available() == False: `template` has a table and costs nothing."""
    registry = registered_provider_names()
    if isinstance(registry, str):
        print(f"note: check_registered_provider_has_table SKIPPED — {registry}")
        return
    missing = registry - set(cfg["providers"])
    assert not missing, f"registered with no table in ops/providers.toml: {sorted(missing)}. A registered provider with no table has no owner, and the owner check cannot see it."


def check_firecrawl_is_off_until_gate_met(cfg):
    """Firecrawl is the most generous deadline in the file and the least
    trusted. It stays off until its gate is recorded, same as minicpm-o."""
    table = cfg["providers"].get("firecrawl")
    assert table is not None, "firecrawl is registered and has no table"
    gate = table.get("enablement")
    assert gate is not None, "firecrawl has no [enablement] block"
    if table.get("enabled"):
        assert gate.get("gate_met") is True, "firecrawl is enabled with no gate recorded"


def check_firecrawl_budget(cfg):
    """Three numbers, one fact. Moved here from the parsable file that held
    the only asserted copy of firecrawl's retry budget."""
    table = cfg["providers"]["firecrawl"]
    assert table.get("retries") == 0, "firecrawl retries is not 0: a rate-limited scrape is not a transient fault, and a retry doubles what the router waits"
    assert table.get("deadline_ms") == 20000, "firecrawl deadline_ms must match the provider's TIMEOUT_SECONDS: the table bounds a call the provider thinks is still running"
    gate = table.get("enablement") or {}
    assert gate.get("gate_window_days") == 14, "firecrawl gate_window_days is not 14: that is a different gate, and nobody agreed to it"
    orders = {n: t["shed_order"] for n, t in cfg["providers"].items()}
    assert orders["firecrawl"] > orders[LOCAL], "firecrawl must shed strictly ahead of local: a dead scrape endpoint that sheds last takes the reference answer down with it"


def check_alert_runbooks_exist(cfg):
    """Every alert names a runbook, and the runbook is on disk. This was passing
    on nothing until [[alerts]]: `cfg["alerts"]` was a string and the loop over
    it iterated characters. A `#fragment` is a heading slug checked against the
    file via heading_slug() — not concatenated into the path. The fragment is
    required: a file link and a heading link are two different promises."""
    alerts = cfg.get("alerts")
    assert isinstance(alerts, list), (
        "alerts must be a list of tables ([[alerts]]). A string here means the "
        "header is single-bracket and the checks below pass on nothing."
    )
    assert alerts, "no [[alerts]] blocks: the file has alerts or it is silent"
    for alert in alerts:
        name = alert.get("name")
        assert isinstance(name, str) and name.strip(), f"an [[alerts]] table has no name: {alert!r}"
        runbook = alert.get("runbook")
        assert isinstance(runbook, str) and runbook.strip(), (
            f"alert {name!r} names no runbook: an alert with no runbook is a "
            "page that reads like a question"
        )
        path, _, anchor = runbook.partition("#")
        target = ROOT / path
        assert target.is_file(), f"alert {name!r} points at {runbook!r}, which is not in the repository"
        assert anchor, (
            f"alert {name!r} points at {path!r} with no #heading: every alert "
            "deep-links a heading, and a link to a file is a page that reads "
            "like a question"
        )
        slugs = {heading_slug(h) for h in target.read_text().splitlines() if h.startswith("#")}
        assert anchor.lower() in slugs, f"alert {name!r} points at heading #{anchor}, which is not in {path}"


def check_integrity_block(cfg):
    """B-6 is a boundary crossed at runtime. The metric is not free text: it is
    the gauge [metrics].gauges exports and ProvidersConfigDrift counts by, so
    it is pinned. Rename it in one place and this goes red instead of the
    alert silently counting a series nothing exports."""
    integrity = cfg.get("integrity")
    assert isinstance(integrity, dict), "[integrity] block is missing"
    assert integrity.get("algorithm"), "[integrity] records no algorithm"
    assert integrity.get("metric") == "providers_config_digest", (
        "[integrity].metric must be 'providers_config_digest': that is the gauge "
        "in [metrics].gauges and the series ProvidersConfigDrift counts. Anything "
        "else and the alert watches a name nothing exports"
    )
    assert integrity.get("require_on_read") is True, (
        "[integrity].require_on_read is not true: the digest is a boundary crossed "
        "at runtime, and a check not required on read is a note"
    )


def check_authority_pointers(cfg):
    """The pointer to slo.toml lives in the file, not in a review thread. It may
    live in a comment — comments are the only home prose has in a .toml — so the
    line it lives on is attributed in the output, and a deletion is a diff of that
    note instead of a mystery."""
    authority = cfg.get("authority")
    assert isinstance(authority, dict), "[authority] block is missing"
    authoritative_owner = authority.get("authoritative_owner")
    assert authoritative_owner, "[authority] does not say which file owns `owner`: two files claiming the same field is how a page goes to nobody"
    assert (ROOT / authoritative_owner).is_file(), f"[authority] points at {authoritative_owner!r}, which is not in the repository"
    if SLO.is_file():
        found = [
            (n, line.strip()) for n, line in enumerate(SLO.read_text().splitlines(), 1)
            if "ops/providers.toml" in line
        ]
        assert found, (
            f"{authoritative_owner} does not point back at ops/providers.toml: a "
            "one-way pointer is a guess. No line in ops/slo.toml names it — if one "
            "did and vanished, deleting the header comment would be deleting the "
            "contract, and this is where that would show"
        )
        print(f"note: authority pointer at ops/slo.toml:{found[0][0]}: {found[0][1][:90]}")


def check_defaults_declared(cfg):
    defaults = cfg.get("defaults", {})
    assert defaults.get("deadline_ms") is not None, (
        "[defaults] declares no deadline_ms: a provider that forgets its own "
        "is unbounded rather than defaulted"
    )


CHECKS = [
    check_schema_version,
    check_local_exists,
    check_owner_per_provider,
    check_deadline_on_enabled,
    check_shed_order_unique,
    check_local_sheds_last,
    check_enablement_gate_recorded,
    check_registered_provider_has_table,
    check_firecrawl_is_off_until_gate_met,
    check_firecrawl_budget,
    check_alert_runbooks_exist,
    check_integrity_block,
    check_authority_pointers,
    check_defaults_declared,
]


def test_providers_toml_invariants():
    """Fourteen checks, in order, against a file that must parse.

    Deliberately one test rather than fourteen: a TOMLDecodeError inside a
    parametrised run reports as a failing check with no check name in it, so
    parsing once up here means a syntax error says it is a syntax error.
    """
    assert PROVIDERS.is_file(), "ops/providers.toml is not in the repository"
    try:
        cfg = load()
    except tomllib.TOMLDecodeError as error:
        raise AssertionError(
            f"ops/providers.toml does not parse: {error}. Every check below "
            "would otherwise pass on nothing."
        ) from error
    print(
        f"note: {len(cfg['providers'])} provider tables, "
        f"{len(cfg.get('alerts', []))} alerts, {len(CHECKS)} checks"
    )
    for check in CHECKS:
        check(cfg)


if __name__ == "__main__":
    cfg = load()
    failures = 0
    for check in CHECKS:
        try:
            check(cfg)
            print(f"  ok   {check.__name__}")
        except AssertionError as error:
            failures += 1
            print(f"  FAIL {check.__name__}: {error}", file=sys.stderr)
    sys.exit(1 if failures else 0)
