# Step 5 - raw before/after change in median wait, with intervals that respect that visits in the same week are not independent,
# plus a survival-style median that counts the patients who gave up and left.
suppressPackageStartupMessages(library(survival))
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))), "00_helpers.R"))
set.seed(2026)
v <- load_visits(); s <- v[!is.na(v$wait_min), ]
by_week <- function(d) split(d$wait_min, d$week)
cluster_boot <- function(d, B = B_BOOT) {                      # resample weeks (with replacement) within the period, pool their visits
  pre <- by_week(d[d$week < CHANGE_WEEK, ]); post <- by_week(d[d$week >= CHANGE_WEEK, ])
  res <- replicate(B, c(median(unlist(pre[sample(length(pre), replace = TRUE)])), median(unlist(post[sample(length(post), replace = TRUE)]))))
  list(pre = quantile(res[1, ], c(.025, .975)), post = quantile(res[2, ], c(.025, .975)), diff = quantile(res[2, ] - res[1, ], c(.025, .975)))
}
rows <- list()
for (typ in c("Booked", "Walk-in", "All")) {
  d <- if (typ == "All") s else s[s$arrival_type == typ, ]
  b <- cluster_boot(d); m0 <- median(d$wait_min[d$week < CHANGE_WEEK]); m1 <- median(d$wait_min[d$week >= CHANGE_WEEK])
  rows[[typ]] <- data.frame(group = typ, median_before = m0, median_after = m1, change = m1 - m0, change_ci_lo = b$diff[1], change_ci_hi = b$diff[2],
                            before_ci_lo = b$pre[1], before_ci_hi = b$pre[2], after_ci_lo = b$post[1], after_ci_hi = b$post[2],
                            n_before = sum(d$week < CHANGE_WEEK), n_after = sum(d$week >= CHANGE_WEEK))
}
ba <- do.call(rbind, rows); rownames(ba) <- NULL
write.csv(ba, file.path(TAB, "before_after_medians.csv"), row.names = FALSE); print(cbind(group = ba$group, round(ba[, 2:7], 1)), row.names = FALSE)
# the clinic's pooled mean (what its own monthly report shows)
cat(sprintf("\nClinic-style pooled average wait: %.1f min before, %.1f min after (%.0f%% lower)\n", mean(s$wait_min[s$week < CHANGE_WEEK]), mean(s$wait_min[s$week >= CHANGE_WEEK]),
            100 * (1 - mean(s$wait_min[s$week >= CHANGE_WEEK]) / mean(s$wait_min[s$week < CHANGE_WEEK]))))

# --- patients who left unseen: Kaplan-Meier median time to being seen (leavers are censored, not ignored) ----------------------------------------------------------
v$time <- ifelse(v$left_before_seen == 1, v$time_to_leave_min, v$wait_min); v$event <- 1 - v$left_before_seen; v$period <- ifelse(v$week >= CHANGE_WEEK, "After rule", "Before rule")
km_rows <- list()
for (typ in c("Booked", "Walk-in")) for (per in c("Before rule", "After rule")) {
  d <- v[v$arrival_type == typ & v$period == per, ]; f <- survfit(Surv(time, event) ~ 1, data = d); q <- summary(f)$table
  km_rows[[paste(typ, per)]] <- data.frame(arrival_type = typ, period = per, n = nrow(d), left_unseen_pct = 100 * mean(d$left_before_seen), km_median = q["median"], km_lo = q["0.95LCL"], km_hi = q["0.95UCL"],
                                           median_seen_only = median(d$wait_min, na.rm = TRUE))
}
km <- do.call(rbind, km_rows); rownames(km) <- NULL; write.csv(km, file.path(TAB, "km_time_to_seen.csv"), row.names = FALSE)
cat("\nTime to being seen counting those who left (Kaplan-Meier) vs the median of seen patients only:\n"); print(cbind(km[, c("arrival_type", "period")], round(km[, c("n", "left_unseen_pct", "km_median", "km_lo", "km_hi", "median_seen_only")], 1)), row.names = FALSE)
