# Step 4 - weekly median wait with bootstrap confidence bands (resample the visits inside each week).
# Run from the project root:  Rscript r/01_weekly_bootstrap.R
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))), "00_helpers.R"))
set.seed(2025)
v <- load_visits(); s <- v[!is.na(v$wait_min), ]; wk <- load_weekly()
boot_med <- function(x, B = B_BOOT) { m <- replicate(B, median(sample(x, length(x), replace = TRUE))); c(lo = unname(quantile(m, 0.025)), hi = unname(quantile(m, 0.975))) }
rows <- list()
for (typ in c("Booked", "Walk-in", "All")) for (w in sort(unique(s$week))) {
  x <- s$wait_min[s$week == w & (typ == "All" | s$arrival_type == typ)]
  ci <- boot_med(x); rows[[length(rows) + 1]] <- data.frame(week = w, arrival_type = typ, n_seen = length(x), median = median(x), ci_lo = ci["lo"], ci_hi = ci["hi"])
}
out <- do.call(rbind, rows); rownames(out) <- NULL
out$period <- ifelse(out$week >= CHANGE_WEEK, "After rule", "Before rule")
write.csv(out, file.path(TAB, "weekly_medians_ci.csv"), row.names = FALSE)
cat(sprintf("Weekly medians with %d-resample bootstrap bands: %d rows. Median band width (booked): %.1f min\n", B_BOOT, nrow(out), median(with(subset(out, arrival_type == "Booked"), ci_hi - ci_lo))))

# the extract the Tableau dashboard reads: one row per week x arrival type, with attendance and staffing alongside
d <- merge(out, wk[, c("week", "week_start", "visits", "visits_per_doctor_day", "doctor_days", "lwbs_rate")], by = "week")
d <- d[order(d$arrival_type, d$week), ]
write.csv(d, file.path(TBL, "weekly_dashboard_data.csv"), row.names = FALSE)
cat("Wrote tableau/weekly_dashboard_data.csv\n")
