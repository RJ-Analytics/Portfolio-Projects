# Cleaning decisions

| # | Finding | Decision | Alternative | Effect |
|---|---|---|---|---|
| 1 | 15 test records (`TEST..`) | Remove | Keep | They have plausible times and would pass for patients |
| 2 | 60 duplicate rows | Drop on Visit_ID after asserting the rows are identical | Drop on patient + time | Safe: a repeat visit by the same patient is not a duplicate |
| 3 | Dates in `dd/mm/yyyy`, `yyyy-mm-dd`, `d-Mon-yyyy` | Parse each by explicit pattern; stop on any unparsed value | `to_datetime` on everything (swaps day and month silently) | 0 unparsed |
| 4 | 12 dates with the year 2024 | Replace the year with 2025 and **verify** the date lies between the dates of the neighbouring Visit_IDs | Drop the rows | All 12 fit |
| 5 | Times in 24-hour and AM/PM | Parse both to minutes since midnight | Convert everything to text | 13,769 AM/PM rows |
| 6 | Arrival and consult time swapped (negative wait of up to 6 hours) | Swap back | Drop | 40 rows; the true wait is then plausible |
| 7 | Consult time AM instead of PM (wait about -700 minutes) | Add 12 hours **only if** the result is a wait of 0-8 hours | Drop | 25 rows |
| 8 | Arrival type blank on 370 rows | Booked if an appointment time or a fast-track tag exists (209); otherwise Walk-in (161), flagged | Unknown category; drop | Booked patients with a lost appointment time are about 4% of the 161: expected error under 7 rows |
| 9 | Outcome blank on 185 rows | Seen if a consult time exists, else Left before seen | Drop | Never contradicts the consult time |
| 10 | **Patients who left before being seen** (no wait) | Keep, flagged. Report the rate; use a censored (Kaplan-Meier) median as a sensitivity check | Drop them (hides the worst waits) | 7.3% to 5.5% of booked and 9.8% to 9.1% of walk-in visits |
| 11 | Age group in 12 spellings | Map to 4 groups | Keep | Descriptive only |
| 12 | Study weeks | Monday-start from 3 Feb; the rule starts Monday 9 Jun (week 19) taken from the change log | Calendar weeks | 39 complete weeks |
| 13 | 10 open days missing from the roster | Fill with the most common number for that weekday and staffing period (flagged) | Drop the days | A wrong guess changes a week's doctor-days by 1-2 out of about 12; flagged in `daily_staffing.csv` |
| 14 | Weekdays with no visits | Treated as closed days, not missing data | Impute | 5 days |

## Consequences
* The cleaned data reproduce the clinic's own monthly average waits to within 0.05 minute, so nothing in the cleaning moved what the clinic already reports.
* Wait is measured from **arrival**, not from the appointment time: a booked patient who arrives early waits longer by definition. This is the patient's experience and the clinic's definition.
* Waits are recorded to the minute, so medians are on a one-minute grid.
