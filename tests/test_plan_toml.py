"""Plan invariants for process/plan.toml.

Owner: Program Alignment. Co-maintainer: Amanda Novak (Head of Safety &
Adversarial Assurance).

Requested in Amanda's review of PR #18, point 2: `issues` became machine-
readable and nothing read it, which made the Definition of Ready aspirational
in TOML. Same shape as ops/providers.toml before PR #17 — contract settled in
prose, enforced by test two commits later. This is the test.

Four assertions:

1. every open issue number appears in exactly one workstream's `issues`
   — no gaps, no double-assignment;
2. every id in `depends_on` exists, and the dependency graph is acyclic;
3. every workstream has id, lead, goal, confidence;
4. confidence is one of green | amber | red.

Assertion 1 is the one that matters, because it means plan coverage stops
being a number someone types into a comment.

`OPEN_ISSUES` is a dated snapshot of the open issue numbers at the last
alignment ceremony. It is the one manual field, and it is refreshed in the
ceremony, not in this file. When it fails because an issue closed or opened,
that is the ceremony doing its job.

Standard library only.
"""

import tomllib
from pathlib import Path

PLAN_PATH = Path(__file__).resolve().parents[1] / "process" / "plan.toml"

# Snapshot: open issues as at the 2027-01-01 alignment. Refresh at ceremony.
OPEN_ISSUES = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15})

REQUIRED_FIELDS = ("id", "lead", "goal", "confidence")
VALID_CONFIDENCE = frozenset({"green", "amber", "red"})


def _load():
    with PLAN_PATH.open("rb") as handle:
        return tomllib.load(handle)


def _workstreams():
    return _load()["workstream"]


def test_plan_parses():
    """A file that does not parse is asserted by nothing."""
    assert _load(), "process/plan.toml parsed to an empty document"


def test_every_workstream_has_required_fields():
    for ws in _workstreams():
        for field in REQUIRED_FIELDS:
            value = ws.get(field)
            assert isinstance(value, str) and value.strip(), (
                f"{ws.get('id', '<no id>')} is missing '{field}'"
            )


def test_confidence_is_a_known_colour():
    for ws in _workstreams():
        assert ws["confidence"] in VALID_CONFIDENCE, (
            f"{ws['id']} has confidence {ws['confidence']!r}, "
            f"expected one of {sorted(VALID_CONFIDENCE)}"
        )


def test_dependencies_exist_and_graph_is_acyclic():
    workstreams = _workstreams()
    ids = {ws["id"] for ws in workstreams}
    assert len(ids) == len(workstreams), "duplicate workstream id in the plan"

    edges = {ws["id"]: list(ws.get("depends_on", [])) for ws in workstreams}
    for ws_id, deps in edges.items():
        for dep in deps:
            assert dep in ids, f"{ws_id} depends on unknown workstream {dep}"
            assert dep != ws_id, f"{ws_id} depends on itself"

    # Depth-first with colours: 0 unvisited, 1 on the stack, 2 done.
    state = {ws_id: 0 for ws_id in ids}

    def visit(ws_id, path):
        assert state[ws_id] != 1, (
            "dependency cycle: " + " -> ".join(path + [ws_id])
        )
        state[ws_id] = 1
        for dep in edges[ws_id]:
            visit(dep, path + [ws_id])
        state[ws_id] = 2

    for ws_id in sorted(ids):
        if state[ws_id] == 0:
            visit(ws_id, [])


def test_every_open_issue_belongs_to_exactly_one_workstream():
    seen = {}
    for ws in _workstreams():
        for number in ws.get("issues", []):
            assert isinstance(number, int), (
                f"{ws['id']} has a non-integer issue number: {number!r}"
            )
            seen.setdefault(number, []).append(ws["id"])

    gaps = sorted(OPEN_ISSUES - set(seen))
    doubled = sorted(n for n, owners in seen.items() if len(owners) > 1)
    unknown = sorted(set(seen) - OPEN_ISSUES)

    assert not gaps, f"open issues with no workstream: {gaps}"
    assert not doubled, (
        "issues assigned to more than one workstream: "
        + ", ".join(f"#{n} -> {owners}" for n, owners in ((n, seen[n]) for n in doubled))
    )
    assert not unknown, (
        f"workstreams claim issues that are not in the snapshot: {unknown}. "
        "Closed or renumbered? Refresh OPEN_ISSUES at the alignment ceremony."
    )
