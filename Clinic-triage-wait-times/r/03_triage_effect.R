# Step 6 - how much of the fall is the triage rule, and how much is the seasonal fall in attendance (and the extra Wednesday doctor)?
#
# Idea: waits depend on how busy the clinic is. Using only the weeks BEFORE the rule, estimate how the weekly median wait moves with
# load (visits per doctor-day). Apply that relationship to the busyness actually seen AFTER the rule: this is the wait we would
# have expected without the rule. The gap between observed and expected is the effect of the rule.
suppressPackageStartupMessages({ library(sandwich); library(lmtest) })
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))), "00_helpers.R"))
set.seed(2027)
w <- load_weekly(); pre <- w[w$week < CHANGE_WEEK, ]; post <- w[w$week >= CHANGE_WEEK, ]

effect_for <- function(ycol, label) {
  f <- as.formula(paste(ycol, "~ visits_per_doctor_day")); m <- lm(f, data = pre)
  cf <- predict(m, newdata = post); eff <- mean(post[[ycol]] - cf)
  # uncertainty: resample pre weeks (refit the relationship) and post weeks (new observed mean and load), 4000 times
  bt <- replicate(4000, { p <- pre[sample(nrow(pre), replace = TRUE), ]; q <- post[sample(nrow(post), replace = TRUE), ]
                          mm <- lm(f, data = p); mean(q[[ycol]] - predict(mm, newdata = q)) })
  # common-support check: only post weeks whose load lies inside the range seen before the rule
  rng <- range(pre$visits_per_doctor_day); inside <- post$visits_per_doctor_day >= rng[1] & post$visits_per_doctor_day <= rng[2]
  eff_in <- mean(post[[ycol]][inside] - predict(m, newdata = post[inside, ]))
  # alternative: one regression on all weeks with a post-rule indicator (Newey-West errors)
  m2 <- lm(as.formula(paste(ycol, "~ visits_per_doctor_day + post")), data = w); ct <- coeftest(m2, vcov. = NeweyWest(m2, lag = 2, prewhite = FALSE, adjust = TRUE))
  tc <- qt(.975, df.residual(m2)); a <- ct["post", 1]; se <- ct["post", 2]
  list(rows = data.frame(group = label, method = c("Load-adjusted counterfactual (pre-rule weeks only)", "  same, only post weeks inside the pre-rule load range", "Regression on all weeks with post indicator (Newey-West)", "Raw change in weekly median (no adjustment)"),
                         effect_min = c(eff, eff_in, a, mean(post[[ycol]]) - mean(pre[[ycol]])),
                         ci_lo = c(unname(quantile(bt, .025)), NA, a - tc * se, NA), ci_hi = c(unname(quantile(bt, .975)), NA, a + tc * se, NA),
                         note = c(sprintf("slope %.2f min per extra visit per doctor-day, R2 %.2f", coef(m)[2], summary(m)$r.squared), sprintf("%d of %d post weeks inside the range", sum(inside), nrow(post)), sprintf("load slope %.2f", coef(m2)[2]), "mean of weekly medians after minus before")),
       model = m, cf = cf, inside = inside, rng = rng)
}
b <- effect_for("median_booked", "Booked"); wk <- effect_for("median_walkin", "Walk-in")
res <- rbind(b$rows, wk$rows); rownames(res) <- NULL
write.csv(res, file.path(TAB, "triage_effect.csv"), row.names = FALSE)
print(cbind(res[, 1:2], round(res[, 3:5], 1)), row.names = FALSE)
cat(sprintf("\nPre-rule load range: %.1f to %.1f visits per doctor-day; post-rule: %.1f to %.1f (%d of %d post weeks inside the pre range)\n", b$rng[1], b$rng[2],
            min(post$visits_per_doctor_day), max(post$visits_per_doctor_day), sum(b$inside), nrow(post)))
# decomposition of the booked fall (visit-level medians, from step 5, split with the weekly-median adjustment)
ba <- read.csv(file.path(TAB, "before_after_medians.csv")); raw_change <- ba$change[ba$group == "Booked"]
adj <- res$effect_min[res$group == "Booked" & grepl("^Load-adjusted", res$method)]
dec <- data.frame(component = c("Raw change in median wait, booked patients", "  due to the triage rule (load-adjusted)", "  due to lower load: seasonal fall in attendance and the extra Wednesday doctor"),
                  minutes = c(raw_change, adj, raw_change - adj)); write.csv(dec, file.path(TAB, "booked_change_decomposition.csv"), row.names = FALSE)
print(cbind(dec[1], round(dec[2], 1)), row.names = FALSE)
# load response table for the figures and the docs
lr <- data.frame(group = c("Booked", "Walk-in"), slope = c(coef(b$model)[2], coef(wk$model)[2]), intercept = c(coef(b$model)[1], coef(wk$model)[1]),
                 r2 = c(summary(b$model)$r.squared, summary(wk$model)$r.squared), pre_load_min = b$rng[1], pre_load_max = b$rng[2], n_pre_weeks = nrow(pre), n_post_weeks = nrow(post))
write.csv(lr, file.path(TAB, "load_response.csv"), row.names = FALSE)
# keep the counterfactual path for the figures
cfp <- data.frame(week = post$week, observed = post$median_booked, expected_without_rule = as.numeric(b$cf), load = post$visits_per_doctor_day,
                  observed_walkin = post$median_walkin, expected_walkin = as.numeric(wk$cf))
write.csv(cfp, file.path(TAB, "counterfactual_path.csv"), row.names = FALSE)
