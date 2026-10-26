# Step 7 - the four charts that carry the story (these are also what the Tableau dashboard shows).
suppressPackageStartupMessages(library(survival))
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))), "00_helpers.R"))
ci <- read.csv(file.path(TAB, "weekly_medians_ci.csv")); ci <- ci[ci$arrival_type %in% c("Booked", "Walk-in"), ]
ba <- read.csv(file.path(TAB, "before_after_medians.csv")); cfp <- read.csv(file.path(TAB, "counterfactual_path.csv")); eff <- read.csv(file.path(TAB, "triage_effect.csv"))
w <- load_weekly(); lr <- read.csv(file.path(TAB, "load_response.csv"))

# 04 weekly medians with bootstrap bands -----------------------------------------------------------------------------------------------------------------
lab <- data.frame(arrival_type = c("Booked", "Walk-in"), x = 19.3, y = c(max(ci$ci_hi[ci$arrival_type == "Booked"]), max(ci$ci_hi[ci$arrival_type == "Walk-in"])))
p1 <- ggplot(ci, aes(week, median, colour = arrival_type, fill = arrival_type)) +
  annotate("rect", xmin = CHANGE_WEEK - 0.5, xmax = max(ci$week) + 0.5, ymin = -Inf, ymax = Inf, fill = "grey90", alpha = 0.6) +
  geom_ribbon(aes(ymin = ci_lo, ymax = ci_hi), alpha = 0.22, colour = NA) + geom_line(linewidth = 0.9) + geom_point(size = 1.4) +
  geom_vline(xintercept = CHANGE_WEEK - 0.5, linetype = 2) + facet_wrap(~arrival_type, ncol = 1) +
  scale_colour_manual(values = COL, guide = "none") + scale_fill_manual(values = COL, guide = "none") +
  labs(title = "Weekly median wait before the doctor, with 95% bootstrap bands",
       subtitle = sprintf("Shaded = new triage rule from week %d. Booked patients: median %.0f min before, %.0f min after", CHANGE_WEEK, ba$median_before[ba$group == "Booked"], ba$median_after[ba$group == "Booked"]),
       x = "Study week", y = "Median wait (minutes)")
ggsave(file.path(FIG, "04_weekly_medians_with_bands.png"), p1, width = 9, height = 6, dpi = 160)

# 05 observed vs expected without the rule ----------------------------------------------------------------------------------------------------------------------
pre <- w[w$week < CHANGE_WEEK, ]
adj <- eff$effect_min[eff$group == "Booked" & grepl("^Load-adjusted", eff$method)]; lo <- eff$ci_lo[eff$group == "Booked" & grepl("^Load-adjusted", eff$method)]; hi <- eff$ci_hi[eff$group == "Booked" & grepl("^Load-adjusted", eff$method)]
p2 <- ggplot() +
  geom_line(data = pre, aes(week, median_booked, colour = "Observed"), linewidth = 0.9) +
  geom_ribbon(data = cfp, aes(week, ymin = pmin(observed, expected_without_rule), ymax = pmax(observed, expected_without_rule)), fill = "#CFE3E8", alpha = 0.8) +
  geom_line(data = cfp, aes(week, observed, colour = "Observed"), linewidth = 0.9) +
  geom_line(data = cfp, aes(week, expected_without_rule, colour = "Expected without the rule"), linewidth = 1, linetype = 2) +
  geom_vline(xintercept = CHANGE_WEEK - 0.5, linetype = 3) +
  scale_colour_manual(values = c(Observed = "#0F4C5C", `Expected without the rule` = "#E36414"), name = NULL) +
  labs(title = sprintf("Part of the fall is a quieter clinic; the rule itself is worth about %.0f minutes", abs(adj)),
       subtitle = sprintf("Expected = the pre-rule link between load and wait, applied to post-rule load\nRule effect %.1f min (95%% bootstrap interval %.1f to %.1f)", adj, lo, hi),
       x = "Study week", y = "Weekly median wait, booked patients (min)")
ggsave(file.path(FIG, "05_observed_vs_expected_booked.png"), p2, width = 9, height = 4.6, dpi = 160)

# 06 load vs wait --------------------------------------------------------------------------------------------------------------------------------------------------------------
w$phase <- ifelse(w$week < CHANGE_WEEK, "Before the rule", "After the rule")
b <- lr[lr$group == "Booked", ]
p3 <- ggplot(w, aes(visits_per_doctor_day, median_booked, colour = phase)) +
  geom_abline(slope = b$slope, intercept = b$intercept, colour = "grey40", linetype = 2) +
  annotate("rect", xmin = b$pre_load_min, xmax = b$pre_load_max, ymin = -Inf, ymax = Inf, fill = "grey85", alpha = 0.45) +
  geom_point(size = 2.2) + scale_colour_manual(values = c(`Before the rule` = "#8C8C8C", `After the rule` = "#0F4C5C"), name = NULL) +
  labs(title = "Busier weeks mean longer waits; after the rule the same load gives shorter waits",
       subtitle = "Dashed line: fitted on pre-rule weeks only. Grey band: load range seen before the rule (outside it the line is extrapolated)",
       x = "Visits per doctor-day (weekly)", y = "Weekly median wait, booked (min)")
ggsave(file.path(FIG, "06_load_vs_wait.png"), p3, width = 8.5, height = 4.8, dpi = 160)

# 07 who gives up: time to being seen with leavers counted ------------------------------------------------------------------------------------------------------------------------
v <- load_visits(); v$time <- ifelse(v$left_before_seen == 1, v$time_to_leave_min, v$wait_min); v$event <- 1 - v$left_before_seen
v$period <- factor(ifelse(v$week >= CHANGE_WEEK, "After rule", "Before rule"), levels = c("Before rule", "After rule"))
bk <- v[v$arrival_type == "Booked", ]; f <- survfit(Surv(time, event) ~ period, data = bk)
sv <- data.frame(time = f$time, surv = f$surv, period = rep(names(f$strata), f$strata)); sv$period <- sub("period=", "", sv$period)
p4 <- ggplot(sv, aes(time, 1 - surv, colour = period)) + geom_step(linewidth = 1) + scale_colour_manual(values = c(`Before rule` = "#8C8C8C", `After rule` = "#0F4C5C"), name = NULL) +
  coord_cartesian(xlim = c(0, 240)) + scale_y_continuous(labels = scales::percent) + geom_hline(yintercept = 0.5, linetype = 3) +
  labs(title = "Share of booked patients seen by each wait time", subtitle = "Patients who left unseen are counted as still waiting, not dropped", x = "Minutes since arrival", y = "Seen by this time")
ggsave(file.path(FIG, "07_time_to_seen_booked.png"), p4, width = 8.5, height = 4.6, dpi = 160)
cat("Wrote figures 04-07\n")
