# Churn definitions

Churn is a modelling choice, not a fact in the data. This project uses two definitions, each for a clear purpose.

## Population

Members who bought at least once in the **180 days before the snapshot date**. A member who has been silent for 8 months
is already gone; including them makes any model look better than it is.

## Outcome window

The 92 days after the snapshot (e.g. snapshot 30 Sep 2025 -> outcome 1 Oct-31 Dec 2025).

## Definition A - flat (used as the **model target**)

`churn_flat = 1` if the member made **no purchase** in the outcome window.

- Pro: purely a future event; cannot be derived from the features.
- Con: a member who normally shops every 100 days looks like a churner.
- Mitigation: the model is given each member's own cadence (`median_gap_days`, `gap_ratio`).

## Definition B - member-relative (used for **business reporting**)

`churn_relative = 1` if there is no purchase in the window **and** the silence at the end of the window is longer than
2 x the member's own median gap (minimum 30 days; members with a single purchase use the population median).

- Pro: does not punish naturally slow shoppers (the typical member's median gap is about 35 days).
- Con: partly defined by the features, so it is not used as a training target (that would be circular).
- Sensitivity: scores from the model still rank members under this definition (AUC about 0.65-0.67).

## Why not "no purchase in 90 days"?

Purchase gaps are wide: median 26 days, 75th percentile 57, 90th percentile 106. 13% of all gaps between consecutive
purchases are longer than 90 days, yet those members came back. A fixed 90-day rule would call them churned.

## Leakage controls

- Every feature uses only transactions on or before the snapshot.
- Train, validate and test snapshots are in time order; the test outcome window (Oct-Dec 2025) is never seen in training.
  The last training outcome window ends on 30 Sep 2025, the test snapshot date.
- Hyper-parameters are chosen on the validation snapshot; the test snapshot is used once.
- CRM status is excluded from features (it is hand-edited after the fact).
- Join dates were repaired from first-purchase dates before tenure was computed (49 members).
