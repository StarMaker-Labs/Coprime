# Plan coverage report — week 52, 2027

*Owner: Program Alignment. Produced by the alignment ceremony. Rev 2 after Amanda Novak's review of PR #18.*

Coverage answers one question: **of the issues we have open, how many does the plan know about?** It says nothing about whether we shipped anything. High coverage with low delivery is a plan that is accurate and a lab that is standing still. Both of those are useful to know.

## Headline

| Measure | Before this week | Now |
|---|---|---|
| Open issues | 15 | 15 |
| Mapped to a workstream | 3 | 15 |
| **Coverage** | **20%** | **100%** |
| Workstreams | 5 | 9 |
| Workstreams with a goal statement | 4 | 8 |
| Confidence: green / amber / red | 3 / 2 / 0 | 5 / 4 / 0 |

> **Read this row before you read the chart.** 20% and 100% are both correct and they are not the same measurement. The 20% was measured against a five-workstream plan that accounted for three issues. The 100% is measured against a nine-workstream plan written this week. Changing the denominator changes the number; it does not change the lab. A combiner is only ever compared at a fixed pair of components, and if you change the pair the ranking can reverse — same animal, different field.

## Coverage by workstream

| WS | Name | Lead | Confidence | Issues | Notes |
|---|---|---|---|---|---|
| WS-0 | Program Alignment | Scott | green | #4, #15 | Cross-cutting. Depends on nothing. |
| WS-1 | Quintessence 3.0 | Ines | amber | — | Release bar only; research moved to WS-8. |
| WS-2 | Omni layer | Rory | green | #2, #9 | Goal met at two providers. |
| WS-3 | Assurance | Amanda | amber | #5, #11 | Moved red → amber, accepted by the lead. |
| WS-4 | Launch | Lauren | green | #6, #14 | Naming decision pending, not a dependency edge. |
| WS-5 | Simplification | Konrad | amber | #3, #10 | Goal statement still awaiting. |
| WS-6 | Planetary Infrastructure | Mark | green | #8 | New. Drills live here. |
| WS-7 | Language & Inclusion | Helen | green | #7, #13 | New. |
| WS-8 | Research & Traces | Ines | amber | #1, #12 | New. |

## What moved

| Item | WS | Effect on the plan |
|---|---|---|
| PR #16 MiniCPM-o 5.5 | WS-2 | Second provider. WS-2 goal met. |
| PR #17 provider supervision | WS-6, WS-3 | Created WS-6. Moved WS-3 red → amber. |
| PR #19 Firecrawl | — | Opened an hour ago. **Not in this snapshot.** |

## Gaps found

| Gap | Status |
|---|---|
| Twelve issues with no workstream | Closed by the plan PR |
| Capacity and drills had no home | Closed — WS-6 |
| Documentation had no home | Closed — WS-7 |
| Un-estimable research set WS-1's colour | Closed — WS-8 |
| `issues` machine-readable but not machine-checked | Closed — `tests/test_plan_toml.py` |
| WS-4 depended on itself | Closed — rev 2 |
| WS-0 blocked all eight workstreams | Closed — inverted |
| WS-5 goal statement empty | Open |
| #15 velocity decision open | Open — this is the report's own caveat |

## Risks to the plan

1. **Coverage went up 80 points in one PR and almost none of it is delivery.** Flagged in the headline row itself now, not only here, because the headline row is what gets screenshotted.
2. **Nine workstreams, one alignment ceremony a week.** Splitting is cheap; keeping nine leads current is not. Candidate for a shorter alignment.
3. **Snapshot staleness.** 100% was true on the day. #19 is not in it. The next provider moves the denominator and the number with it, which is a reason to run the ceremony, not a reason to distrust the report.
4. **`ops/providers.toml` does not parse** (line 202, inherited from #17). Not this PR's doing, but it is the same lesson in a file that already had a validator: contract in prose, enforced by test.

## Drills

| Half | Workstream |
|---|---|
| The drill | WS-6 |
| The finding the drill discovers | WS-3 |

## Actions

| Action | Owner | Due |
|---|---|---|
| Confirm workstream, lead and confidence | All leads | End of day |
| `ops/providers.toml` line 202 parse error | Mark | Alignment |
| Absorb coverage-vs-delivery into the velocity definition | Scott | #15 |
| Propose WS-2's next goal | Rory | Alignment |
| Propose WS-5's goal statement | Konrad | When ready |
| Rule on where drills are recorded | Mark | Alignment — answered, WS-6 |
| Say whether #13 is docs or naming | Helen | Alignment |
| Steering: WS-6 ↔ WS-3 dependency | Scott | Steering |

*Coverage is not velocity. I am writing that down first so it is there when someone asks — and now something reads the plan, so the next number is not one I typed.*
