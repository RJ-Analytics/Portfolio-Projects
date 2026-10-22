# Step 6 - main distributed-lag model: how much of a depreciation reaches consumer prices, and when?
# Run from the project root:  Rscript r/01_distributed_lag.R
suppressPackageStartupMessages({ library(ggplot2); library(tseries) })
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))), "00_helpers.R"))
tables <- file.path(ROOT, "reports", "tables"); figs <- file.path(ROOT, "reports", "figures")
d <- load_data()
m <- estimate(d, dep = "dl_cpi", K = 4)
fit <- m$fit

cat("\nDistributed-lag model, headline CPI, n =", m$n, "quarters\n")
print(round(m$table, 3), row.names = FALSE)
tt <- m$total
cat(sprintf("\nCumulative pass-through over 4 quarters: %.3f  (HAC se %.3f, 95%% CI %.3f to %.3f); peak at lag %d\n",
            tt$cumulative, tt$se, tt$ci_lo, tt$ci_hi, m$peak))

write.csv(m$table, file.path(tables, "lag_coefficients.csv"), row.names = FALSE)
write.csv(m$cum, file.path(tables, "cumulative_passthrough.csv"), row.names = FALSE)

# --- full coefficient table incl. controls (HAC standard errors) ------------------------------------------------------------
ct <- coeftest(fit, vcov. = m$V)
full <- data.frame(term = rownames(ct), estimate = ct[, 1], se = ct[, 2], t = ct[, 3], p = ct[, 4], row.names = NULL)
write.csv(full, file.path(tables, "model_coefficients_full.csv"), row.names = FALSE)

# --- diagnostics -------------------------------------------------------------------------------------------------------------------
bg <- bgtest(fit, order = 2); bp <- bptest(fit); rs <- resettest(fit, power = 2, type = "fitted"); jb <- jarque.bera.test(residuals(fit))
dw <- dwtest(fit)
diag <- data.frame(
  item = c("observations", "R-squared", "adjusted R-squared", "AIC", "Residual std error", "Durbin-Watson", "Breusch-Godfrey (order 2) p",
           "Breusch-Pagan p", "RESET p", "Jarque-Bera (normal residuals) p", "Newey-West lags"),
  value = c(m$n, summary(fit)$r.squared, summary(fit)$adj.r.squared, AIC(fit), summary(fit)$sigma, unname(dw$statistic), bg$p.value, bp$p.value,
            rs$p.value, jb$p.value, NW_LAGS))
write.csv(diag, file.path(tables, "model_diagnostics.csv"), row.names = FALSE)
print(data.frame(item = diag$item, value = round(diag$value, 3)), row.names = FALSE)

# --- figures --------------------------------------------------------------------------------------------------------------------------
theme_set(theme_minimal(base_size = 11) + theme(plot.title = element_text(face = "bold"), panel.grid.minor = element_blank()))
tab <- m$table; tab$is_peak <- tab$lag == m$peak
p1 <- ggplot(tab, aes(lag, coef)) +
  geom_hline(yintercept = 0, colour = "grey40") +
  geom_col(aes(fill = is_peak), width = 0.55) + scale_fill_manual(values = c(`FALSE` = "#8FB8C2", `TRUE` = "#0F4C5C"), guide = "none") +
  geom_errorbar(aes(ymin = ci_lo, ymax = ci_hi), width = 0.18, colour = "#E36414", linewidth = 0.7) +
  scale_x_continuous(breaks = 0:4, labels = c("same quarter", paste0("+", 1:4, " q"))) +
  labs(title = "When does a weaker shilling reach prices?",
       subtitle = sprintf("Effect of a 1%% depreciation on CPI, by quarter (95%% HAC intervals); peak at +%d quarters", m$peak),
       x = NULL, y = "Percentage points of CPI")
ggsave(file.path(figs, "03_lag_profile.png"), p1, width = 7.5, height = 4.2, dpi = 160)
cum <- m$cum
p2 <- ggplot(cum, aes(horizon, cumulative)) +
  geom_hline(yintercept = 0, colour = "grey40") +
  geom_ribbon(aes(ymin = ci_lo, ymax = ci_hi), fill = "#CFE3E8") + geom_line(colour = "#0F4C5C", linewidth = 1.2) + geom_point(colour = "#0F4C5C", size = 2.6) +
  geom_text(aes(label = sprintf("%.2f", cumulative)), vjust = -1.1, size = 3.3) +
  scale_x_continuous(breaks = 0:4, labels = c("same quarter", paste0("+", 1:4, " q"))) +
  labs(title = sprintf("Cumulative pass-through reaches %.2f within a year", tt$cumulative),
       subtitle = "Running total of the lag coefficients with 95% confidence band", x = NULL, y = "Cumulative effect on CPI (pp per 1% depreciation)")
ggsave(file.path(figs, "04_cumulative_passthrough.png"), p2, width = 7.5, height = 4.2, dpi = 160)

# fitted vs actual
dd <- m$data; dd$fitted <- fitted(fit); dd$t <- seq_len(nrow(dd))
p3 <- ggplot(dd, aes(t)) + geom_line(aes(y = dl_cpi, colour = "Actual"), linewidth = 1) + geom_line(aes(y = fitted, colour = "Model"), linewidth = 1, linetype = 2) +
  scale_colour_manual(values = c(Actual = "#0F4C5C", Model = "#E36414"), name = NULL) +
  scale_x_continuous(breaks = seq(1, nrow(dd), 4), labels = dd$quarter[seq(1, nrow(dd), 4)]) +
  labs(title = "Quarterly CPI inflation: actual and model fit", x = NULL, y = "% quarter on quarter") + theme(legend.position = "bottom")
ggsave(file.path(figs, "05_model_fit.png"), p3, width = 8, height = 4, dpi = 160)
cat("\nWrote tables and figures 03-05.\n")
