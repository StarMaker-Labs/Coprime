# Plan coverage report — week 52, 2027

*Owner: Program Alignment. Produced by the alignment ceremony.*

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

## Coverage by workstream

| WS | Name | Lead | Confidence | Issues | Notes |
|---|---|---|---|---|---|
| WS-0 | Program Alignment | Scott | green | #4, #15 | New. Cross-cutting. |
| WS-1 | Quintessence 3.0 | Ines | amber | — | Release bar only; research moved to WS-8. |
| WS-2 | Omni layer | Rory | green | #2, #9 | Goal met at two providers. |
| WS-3 | Assurance | Amanda | amber | #5, #11 | Moved red → amber. |
| WS-4 | Launch | Lauren | green | #6, #14 | Naming decision pending. |
| WS-5 | Simplification | Konrad | amber | #3, #10 | Goal statement still awaiting. |
| WS-6 | Planetary Infrastructure | Mark | green | #8 | New. |
| WS-7 | Language & Inclusion | Helen | green | #7, #13 | New. |
| WS-8 | Research & Traces | Ines | amber | #1, #12 | New. |

## What moved

| Item | WS | Effect on the plan |
|---|---|---|
| PR #16 MiniCPM-o 5.5 | WS-2 | Second provider. WS-2 goal met. |
| PR #17 provider supervision | WS-6, WS-3 | Created WS-6. Moved WS-3 red → amber. |

## Gaps found

| Gap | Status |
|---|---|
| Twelve issues with no workstream | Closed by the plan PR |
| Capacity and drills had no home | Closed — WS-6 |
| Documentation had no home | Closed — WS-7 |
| Un-estimable research set WS-1's colour | Closed — WS-8 |
| WS-5 goal statement empty | Open |
| #15 velocity decision open | Open — this is the report's own caveat |

## Risks to the plan

1. **Coverage went up 80 points in one PR and almost none of it is delivery.** Flagged so nobody reads the chart kindly.
2. **Nine workstreams, one alignment ceremony a week.** Splitting is cheap; keeping nine leads current is not. Candidate for a shorter alignment.
3. **WS-0 depends on everything**, which means it blocks everything. That is probably wrong and I will find out at steering.

## Actions

| Action | Owner | Due |
|---|---|---|
| Confirm workstream, lead and confidence | All leads | End of day |
| Absorb coverage-vs-delivery into the velocity definition | Scott | #15 |
| Propose WS-2's next goal | Rory | Alignment |
| Propose WS-5's goal statement | Konrad | When ready |
| Rule on where drills are recorded | Mark | Alignment |
| Say whether #13 is docs or naming | Helen | Alignment |

*Coverage is not velocity. I am writing that down first so it is there when someone asks.*
