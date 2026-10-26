# Method

## Why medians, and why weekly
Waits are right-skewed (a few very long ones), so the median describes a typical patient better than the mean, which the clinic's report uses. Weekly medians show the trend week by
week; each is based on about 100 booked and 80 walk-in visits.

## Weekly medians with bootstrap bands (`r/01_weekly_bootstrap.R`)
For every week and arrival type: resample the week's waits with replacement 2,000 times, take the median of each resample, and report the 2.5th and 97.5th percentiles. This
covers sampling variation among that week's patients. It does **not** include week-to-week differences in busyness, which is why the before/after interval below resamples weeks.

## Before/after (`r/02_before_after.R`)
Compare the median wait over the 18 weeks before with the 21 weeks after. Visits in the same week are not independent (they share staffing, queue and busyness), so the interval resamples
**weeks** within each period (with replacement), pools their visits, and recomputes both medians 2,000 times.

## Patients who left unseen
A median over seen patients ignores those who gave up. Treating "left after t minutes" as a censored wait (the patient waited at least t) gives a Kaplan-Meier median time to being seen:
booked 67 to 37 minutes, versus 61.5 to 31 among seen patients only. The improvement is similar; the level is higher because the longest waits are included.

## Separating the rule from the quiet (`r/03_triage_effect.R`)
Waits depend on load. Measure load as visits per doctor-day (this captures both the seasonal fall in attendance and the extra Wednesday doctor).
1. Fit `weekly median wait = a + b x load` on the 18 pre-rule weeks only (booked: b = 3.2 minutes per extra visit per doctor-day, R-squared 0.44).
2. Predict the post-rule weeks from their load: the wait expected without the rule.
3. Effect = mean(observed - expected). Interval: resample pre weeks (refit the line) and post weeks, 4,000 times.
4. Sensitivities: only post weeks whose load lies inside the pre-rule range (14 of 21): -13 minutes; one regression on all weeks with a post-rule indicator and Newey-West errors: -11 (-21 to -1).

| Group | Raw change (weekly medians) | Load-adjusted rule effect | Interval |
|---|---|---|---|
| Booked | -26 | **-15** | -30 to -6 |
| Walk-in | -6 | +3 | -10 to +12 |

The rule is aimed at booked patients, so a small adverse effect on walk-ins (+3, not distinguishable from zero) is the expected cost of giving someone priority.

## Limitations
* **Observational, one clinic, 39 weeks.** The load adjustment is an assumption (waits depend on load in the same way before and after); it is not a randomised comparison.
* **Extrapolation.** 7 of the 21 post-rule weeks have a lower load than any pre-rule week, so the line is extended there. The inside-range sensitivity (-13) is the check.
* **Weekly medians are noisy** near capacity: the busiest weeks (47 or more visits per doctor-day) have booked medians of 58 to 92 minutes, including two weeks after the rule (weeks 21 and 23: 86 and 92 minutes) when the fast lane could not cope with the load.
* The load measure folds seasonal attendance and the extra doctor together; they cannot be separated with these data.
* **Simulated data.** The conclusions illustrate the method; the numbers are not a finding about a real clinic.
