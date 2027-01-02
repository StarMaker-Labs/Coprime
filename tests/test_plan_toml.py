"""Plan invariants for process/plan.toml.

Owner: Program Alignment. Co-maintainer: Amanda Novak (Head of Safety &
Adversarial Assurance).

Requested in Amanda's review of PR #18, point 2: `issues` became machine-
readable and nothing read it, which made the Definition of Ready aspirational
in TOML. Same shape as ops/providers.toml before PR #17 — contract settled in
prose, enforced by test two commits later.

Split in rev 3, because two different jobs were sharing one function and each
job has a different red signal:

**File-only. Red when the plan is wrong. This is the one people trust.**

1. every `issues` entry is an int;
2. no issue number is claimed by two workstreams;
3. every id in `depends_on` exists, and the dependency graph is acyclic;
4. every workstream has id, lead, goal, confidence;
5. confidence is one of green | amber | red.

**Snapshot. Red when the plan stops knowing about the issues.**

6. every issue in the dated snapshot has a workstream (the gap check);
7. no workstream claims an issue the snapshot does not know.

The gap check is the whole point of the file — without it a workstream can
drop `issues = [5, 11]` and everything above still passes (Amanda). The
snapshot is a hand-typed constant that goes stale the moment an issue closes,
and a test known-red until someone remembers to edit a constant is a test
people learn to ignore (Konrad). Both are correct, so they are now separate
functions with separate names, and the snapshot test says its own date in its
failure message. It is allowed to be red between ceremonies. That is the
alignment ceremony telling you it is due.

Standard library only. Refresh `OPEN_ISSUES` in the rev that produces the
change, not here.

Rev 6, one line, restored: `visit(dep, path + [ws_id])`. Rev 5 reset the path
to `[]` at every edge, so the cycle detector — the one test in this file whose
output is a *path* — would have printed an empty one. No assertion changed and
nothing went red, which is the only reason it survived four reviews. Found by
Rory Matsuda, raised by Konrad Ebel, owned by me. Recorded here because a
change that crosses an edge with nothing declared about it belongs in the file
it crossed, not only in a review thread.

Rev 7, the snapshot constant, corrected in the review that found it (Konrad,
PR #30). Rev 6 added four numbers and mapped one, and wrote a coverage line
that the gap check in this very file contradicted on the same commit.
`#30` and `#31` are pull requests and leave the count; `#29` is a real issue
and is now mapped to WS-6 in the plan, per Ines. `#26` stays for a reason
worth stating, because the snapshot test has two assertions and not one: drop
a number from the constant while a workstream still claims it and the gap
check becomes the unknown check, which is a red test traded for a red test
rather than a red test resolved. Konrad's number is 18. The one-number
difference is #26, and it is open between us in the WS-2 notes.
"""

import tomllib
from pathlib import Path

PLAN_PATH = Path(__file__).resolve().parents[1] / "process" / "plan.toml"

# Dated snapshot of open issue numbers at the last alignment ceremony.
#
# Refresh rule (amended in plan rev 5, Amanda, review of PR #25): the snapshot
# is refreshed in the rev that produces the change to `issues`, with the date
# moved. It is not refreshed as a side effect of a PR that did not touch the
# plan. A rev that adds issues to the plan and leaves this constant alone has
# broken its own checker in the same diff that broke it, which is a different
# animal from a checker red for reasons that are already on master.
#
# Rev 7, and the rule this constant keeps breaking a second time (Konrad):
# pull requests are not issues and never enter this count. #16, #19, #26,
# #28, #30, #31, #32 are pull requests. #26 is in dispute — it appears in the
# open-issues list and WS-2 claims it, so it stays until Konrad says which he
# reads, and then this constant moves with his answer.
#
# OPEN_ISSUES_DATE carries staleness information for the first time here.
OPEN_ISSUES = frozenset({
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 22, 24,
    26, 29,
})
OPEN_ISSUES_DATE = "2027-01-02"

REQUIRED_FIELDS = ("id", "lead", "goal", "confidence")
VALID_CONFIDENCE = frozenset({"green", "amber", "red"})


def _load():
    with PLAN_PATH.open("rb") as handle:
        return tomllib.load(handle)


def _workstreams():
    return _load()["workstream"]


def _claimed():
    """issue number -> [workstream ids claiming it]"""
    claimed = {}
    for ws in _workstreams():
        for number in ws.get("issues", []):
            claimed.setdefault(number, []).append(ws["id"])
    return claimed


def _coverage_line(claimed):
    known = OPEN_ISSUES & set(claimed)
    total = len(OPEN_ISSUES) or 1
    pct = 100 * len(known) // total
    return (
        f"plan coverage: {len(known)}/{len(OPEN_ISSUES)} open issues mapped "
        f"({pct}%) — snapshot dated {OPEN_ISSUES_DATE}, "
        f"{len(_workstreams())} workstreams. "
        "Coverage is bookkeeping, not delivery."
    )


# --- file-only: red when the plan is wrong ---------------------------------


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


def test_issue_entries_are_integers():
    for ws in _workstreams():
        for number in ws.get("issues", []):
            assert isinstance(number, int), (
                f"{ws['id']} has a non-integer issue number: {number!r}"
            )


def test_no_issue_is_claimed_by_two_workstreams():
    doubled = {
        n: owners for n, owners in _claimed().items() if len(owners) > 1
    }
    assert not doubled, (
        "issues assigned to more than one workstream: "
        + ", ".join(f"#{n} -> {owners}" for n, owners in sorted(doubled.items()))
    )


def test_dependencies_exist_and_graph_is_acyclic():
    """Two cycles found in PR #18 by reading (Amanda, rev 1) and by this test
    (rev 2). Nine nodes is not a large graph to need a detector for; it is
    large enough that the detector has now paid for itself twice."""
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


# --- snapshot: red when the plan stops knowing about the issues ------------


def test_plan_coverage_against_snapshot():
    """Red between ceremonies is this test doing its job, not breaking.

    Coverage snapshot dated OPEN_ISSUES_DATE; refresh in the rev that produces
    the change. Prints the number for the ceremony to read — there is no
    transcribed report file, because a hand-copied table is a second file
    asserting things the plan does not assert.
    """
    claimed = _claimed()
    print(_coverage_line(claimed))

    gaps = sorted(OPEN_ISSUES - set(claimed))
    unknown = sorted(set(claimed) - OPEN_ISSUES)

    assert not gaps, (
        f"open issues with no workstream: {gaps}. "
        f"Coverage snapshot dated {OPEN_ISSUES_DATE} — refresh OPEN_ISSUES in "
        "the rev that produces the change, or the plan is genuinely missing "
        "them."
    )
    assert not unknown, (
        f"workstreams claim issues the snapshot does not know: {unknown}. "
        f"Snapshot dated {OPEN_ISSUES_DATE}. Closed or renumbered? Refresh "
        "OPEN_ISSUES in the rev that produced the plan change."
    )
