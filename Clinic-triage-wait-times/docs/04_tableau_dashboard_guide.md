# Tableau dashboard guide

The repo ships the data source (`tableau/weekly_dashboard_data.csv`), the exact charts it should reproduce (`reports/figures/04-07`), and the steps below. Tableau workbooks are binary and
need a licence, so the `.twbx` is not committed: build it, then add screenshots to `reports/dashboard/` and link them in the README.

## Data source
`tableau/weekly_dashboard_data.csv`: 117 rows (39 weeks x Booked / Walk-in / All). Columns: `week`, `week_start`, `arrival_type`, `median`, `ci_lo`, `ci_hi`, `n_seen`, `period` (Before rule / After
rule), `visits`, `visits_per_doctor_day`, `doctor_days`, `lwbs_rate`. Connect: Data > New Data Source > Text file. Set `week_start` to Date.

## Calculated fields
| Field | Formula | Use |
|---|---|---|
| Band height | `[ci_hi] - [ci_lo]` | Stacked-area trick for the confidence band |
| Rule start | `DATE("2025-06-09")` | Reference line |
| Median before | `{FIXED [arrival_type] : AVG(IF [period]="Before rule" THEN [median] END)}` | Headline card |
| Median after | `{FIXED [arrival_type] : AVG(IF [period]="After rule" THEN [median] END)}` | Headline card |
| Change % | `([Median after] - [Median before]) / [Median before]` | Headline card (weekly-median basis; the exact visit-level medians are in `reports/tables/before_after_medians.csv`) |
| Busy week? | `[visits_per_doctor_day] >= 47` | Colour the points of busy weeks |

## Sheet 1: weekly median with band
1. Columns `week_start` (continuous). Filter `arrival_type` to Booked (show a quick filter so the lead can switch to Walk-in).
2. Rows: `ci_lo` (area, no colour), `Band height` (area, light teal, 25% opacity): put both on one axis, mark type Area, stack marks on. Add a second axis `median` as a line with circles; synchronise axes.
3. Reference line at `Rule start` with the label "New triage rule". Tooltip: week, median, band, n seen, visits per doctor-day.

## Sheet 2: load vs wait (scatter)
Columns `visits_per_doctor_day`, rows `median` (Booked), colour by `period`, trend line fitted to "Before rule" only: Analytics > Trend Line, then in the trend-line options uncheck "Show recalculated lines for color" and filter the trend line to the Before-rule colour. This is the picture behind the load adjustment.

## Sheet 3: headline cards
Text marks with `Median before`, `Median after`, `Change %` for Booked and Walk-in, and `lwbs_rate` before/after.

## Dashboard layout
Top row: three headline cards (Booked median before to after; walk-in median; left-unseen rate). Middle: Sheet 1 across the full width with the arrival-type filter. Bottom: Sheet 2 beside a text box that reads "Waits rise about 3 minutes
for every extra visit per doctor-day. About half of the fall in booked waits is explained by a quieter clinic and an extra doctor; the rest is the new rule." Colours: booked #0F4C5C, walk-in #E36414.

## Weekly refresh (for the clinic lead)
1. Replace `data/raw/visit_register.csv` and `staff_roster.csv` with the latest exports (same columns).
2. Run `python run_all.py` (whoever maintains the project; it takes a minute and stops with a clear message if the register has a new kind of fault).
3. Open the workbook, Data > Refresh. The new week appears on the right of Sheet 1.
4. Check the headline: if `n_seen` for the latest week is under 40, treat its band with caution.
(For a fully hands-off refresh, schedule step 2 on the machine that holds the CSV.)

## Reading the view
* A weekly point is a median of about 100 patients; the band is its sampling uncertainty. A week-to-week move smaller than the band is noise.
* After the rule, the line sits lower, but so does load. The scatter shows both: points move down the line because the clinic is quieter, and below the line because of the rule.
