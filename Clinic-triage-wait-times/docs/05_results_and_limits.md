# Results, and what to tell the clinic

## Findings (simulated data)
| | Before the rule (weeks 1-18) | After (weeks 19-39) | Change (95% interval) |
|---|---|---|---|
| Median wait, **booked** patients | 61.5 min | 31 min | **-30.5** (-41 to -19) |
| Median wait, walk-in patients | 54 min | 45 min | -9 (-18 to +2) |
| The clinic's own pooled **average** wait | 69.7 min | 58.7 min | -16% |
| Left before being seen: booked / walk-in | 7.3% / 9.8% | 5.5% / 9.1% | |
| Time to being seen counting those who left (Kaplan-Meier, booked) | 67 | 37 | -30 |

**What the rule is worth.** Visits per doctor-day fell from 45.3 to 41.9 after the rule (attendance dipped about 6% from week 24 and a third doctor started on Wednesdays in week 33), and waits fall about 3 minutes per
visit per doctor-day, so a quieter clinic explains about half of the booked fall. Load-adjusted, the rule is worth **about 15 minutes (interval -30 to -6)**; a second method gives -11 (-21 to -1). Walk-ins pay a small, not
statistically clear price (+3 minutes, interval -10 to +12).

**Why the clinic's report missed it.** One pooled average mixes two groups moving differently (booked down 50%, walk-ins barely) and a quieter clinic, so it shows a 16% fall and cannot say what caused it.

## What to say plainly
1. The raw 62-to-31-minute fall is real as a description. Roughly half of it is the rule; the other half would have happened anyway with the lower load. Reporting the full 31 minutes as the rule's effect would overstate it.
2. The interval on the rule's effect is wide (-30 to -6): 39 weeks, one clinic. The direction is clear; the size is not.
3. Busy weeks still produce long waits (weeks 21 and 23: 86 and 92 minutes for booked patients). The fast lane helps most when the clinic is not saturated.
4. Patients who give up are 5-10% of visits and are the worst-served; the rule trims the booked group's loss only modestly (7.3% to 5.5%).

## Recommendations the data support
* Keep the rule (booked waits fall under every method used) and keep recording `Triage_Cat` for every visit, including before-rule history if it can be reconstructed.
* Report booked and walk-in waits separately, with the number of patients behind each weekly median, and report the share who left unseen.
* Track visits per doctor-day beside waits so a quiet month is not credited to a policy.
* If staffing changes again, avoid starting it in the same weeks as a policy change.

## Limitations
Observational and simulated; the load adjustment assumes the same load-wait relationship before and after; 7 of 21 post weeks lie outside the pre-rule load range; weekly medians near capacity are volatile; seasonal attendance and the extra doctor cannot be separated.
