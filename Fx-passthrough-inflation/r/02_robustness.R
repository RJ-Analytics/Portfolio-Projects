# Step 7 - does the answer survive reasonable changes? Excluding 2020, other lag lengths, other controls, core CPI, one year left out.
# Run from the project root:  Rscript r/02_robustness.R
suppressPackageStartupMessages(library(ggplot2))
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))), "00_helpers.R"))
tables <- file.path(ROOT, "reports", "tables"); figs <- file.path(ROOT, "reports", "figures")
d <- load_data()
d$covid <- as.numeric(d$covid)

row_of <- function(label, m, note = "") data.frame(spec = label, n = m$n, lags = m$K, cumulative = m$total$cumulative, se = m$total$se,
                                                    ci_lo = m$total$ci_lo, ci_hi = m$total$ci_hi, peak_lag = m$peak, note = note)
# rows needed so that K lags exist: the dataset starts at row 1 (2017Q4); d_fx exists from row 2, so K lags need row >= K + 2
start_for <- function(K) K + 2

specs <- list(
  row_of("Baseline: 4 lags, 4 controls, headline CPI", estimate(d, K = 4)),
  row_of("Exclude all of 2020", estimate(d, K = 4, drop_years = 2020), "the 2020 shock removed (24 quarters)"),
  row_of("Exclude 2020Q2-Q3 only", estimate(d, K = 4, drop_quarters = c("2020Q2", "2020Q3")), "lockdown quarters"),
  row_of("Add a COVID dummy (2020Q2-Q3)", estimate(d, K = 4, controls = c(CONTROLS, "covid"))),
  row_of("Exclude 2022 (high-inflation year)", estimate(d, K = 4, drop_years = 2022)),
  row_of("2 lags", estimate(d, K = 2)), row_of("3 lags", estimate(d, K = 3)),
  row_of("5 lags", estimate(d, K = 5, start_row = start_for(5)), "sample starts one quarter later"),
  row_of("6 lags", estimate(d, K = 6, start_row = start_for(6)), "sample starts two quarters later"),
  row_of("No controls", estimate(d, K = 4, controls = character(0)), "omitted-variable check"),
  row_of("Oil only", estimate(d, K = 4, controls = c("dl_brent", "dl_brent_l1"))),
  row_of("Add policy-rate change (lagged)", estimate(d, K = 4, controls = c(CONTROLS, "d_policy_rate_l1"))),
  row_of("End-of-quarter exchange rate", estimate(d, K = 4, fx_prefix = "fxe_l"), "instead of the quarterly average"),
  row_of("Core CPI as dependent variable", estimate(d, K = 4, dep = "dl_core"), "excludes food crops and energy")
)
rob <- do.call(rbind, specs)
write.csv(rob, file.path(tables, "robustness.csv"), row.names = FALSE)
print(data.frame(rob[, c("spec", "n", "cumulative", "se", "peak_lag")], row.names = NULL), digits = 3)

# --- leave one calendar year out ---------------------------------------------------------------------------------------------------------
loyo <- do.call(rbind, lapply(2019:2025, function(y) { m <- estimate(d, K = 4, drop_years = y); row_of(paste("Leave out", y), m) }))
write.csv(loyo, file.path(tables, "leave_one_year_out.csv"), row.names = FALSE)
cat(sprintf("\nLeave-one-year-out cumulative pass-through: min %.3f, max %.3f (baseline %.3f)\n", min(loyo$cumulative), max(loyo$cumulative), rob$cumulative[1]))

# --- lag length by information criteria, on one common sample (so AIC values are comparable) ------------------------------------------------------
common_start <- start_for(6)
ic <- do.call(rbind, lapply(0:6, function(K) { m <- estimate(d, K = K, start_row = common_start); n <- m$n
  data.frame(lags = K, n = n, aic = AIC(m$fit), bic = BIC(m$fit), adj_r2 = summary(m$fit)$adj.r.squared, cumulative = m$total$cumulative, peak_lag = m$peak) }))
# estimate() keeps in-sample rows, so restrict to the common sample explicitly for fairness
ic$n <- NULL
write.csv(ic, file.path(tables, "lag_selection.csv"), row.names = FALSE)
cat("\nLag selection (common sample):\n"); print(round(ic, 3), row.names = FALSE)

# --- placebo: lead the exchange rate (future depreciation should not move today's prices) ---------------------------------------------------------
lead_by <- function(x, k) c(tail(x, length(x) - k), rep(NA, k))
dp <- d; dp$d_fx <- lead_by(d$d_fx, 2)
for (k in 0:4) dp[[paste0("fx_l", k)]] <- c(rep(NA, k), head(dp$d_fx, nrow(dp) - k))
pl <- estimate(dp, K = 4)
placebo <- data.frame(test = "Placebo: exchange rate led two quarters", cumulative = pl$total$cumulative, se = pl$total$se, ci_lo = pl$total$ci_lo, ci_hi = pl$total$ci_hi)
write.csv(placebo, file.path(tables, "placebo.csv"), row.names = FALSE)
cat(sprintf("\nPlacebo (future depreciation): cumulative %.3f, 95%% CI %.3f to %.3f\n", pl$total$cumulative, pl$total$ci_lo, pl$total$ci_hi))

# --- figure: forest plot of cumulative pass-through across specifications -----------------------------------------------------------------------------
rob$spec <- factor(rob$spec, levels = rev(rob$spec))
theme_set(theme_minimal(base_size = 10.5) + theme(plot.title = element_text(face = "bold"), panel.grid.minor = element_blank()))
p <- ggplot(rob, aes(cumulative, spec)) +
  annotate("rect", xmin = rob$ci_lo[1], xmax = rob$ci_hi[1], ymin = -Inf, ymax = Inf, fill = "#CFE3E8", alpha = 0.5) +
  geom_vline(xintercept = rob$cumulative[1], colour = "#0F4C5C", linetype = 2) +
  geom_errorbarh(aes(xmin = ci_lo, xmax = ci_hi), height = 0.25, colour = "#8C8C8C") +
  geom_point(aes(colour = spec == levels(spec)[length(levels(spec))]), size = 2.6) + scale_colour_manual(values = c(`TRUE` = "#E36414", `FALSE` = "#0F4C5C"), guide = "none") +
  labs(title = "The pass-through estimate under 14 different specifications",
       subtitle = "Cumulative effect over a year, with 95% intervals; shaded = baseline interval", x = "Percentage points of CPI per 1% depreciation", y = NULL)
ggsave(file.path(figs, "06_robustness_forest.png"), p, width = 9, height = 5.2, dpi = 160)
cat("Wrote robustness tables and figure 06.\n")
