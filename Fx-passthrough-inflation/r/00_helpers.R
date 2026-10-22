# Shared helpers for the distributed-lag models.
# Model:  dl_cpi[t] = a + sum_{k=0..K} b_k * d_fx[t-k] + controls + e[t]
# Both variables are 100 x log differences, so b_k is "percentage points of CPI per percentage point of depreciation".
suppressPackageStartupMessages({ library(sandwich); library(lmtest) })

args_root <- function() {
  a <- commandArgs(trailingOnly = FALSE); f <- sub("--file=", "", a[grep("--file=", a)])
  normalizePath(file.path(dirname(f), ".."))
}
ROOT <- args_root()
NW_LAGS <- 3          # Newey-West truncation lag, floor(4*(n/100)^(2/9)) for n = 28
CONTROLS <- c("dl_brent", "dl_brent_l1", "dl_uscpi", "output_gap_pct")

load_data <- function() {
  d <- read.csv(file.path(ROOT, "data", "processed", "analysis_dataset.csv"), stringsAsFactors = FALSE)
  d$in_sample <- d$in_sample %in% c(TRUE, "True", "TRUE")
  lag_by <- function(x, k) if (k == 0) x else c(rep(NA, k), head(x, length(x) - k))
  for (k in 0:6) { d[[paste0("fx_l", k)]] <- lag_by(d$d_fx, k); d[[paste0("fxe_l", k)]] <- lag_by(d$d_fx_eop, k) }
  d$dl_brent_l1 <- lag_by(d$dl_brent, 1)
  d$d_policy_rate_l1 <- lag_by(d$d_policy_rate, 1)
  d
}

# Estimate the distributed-lag model and return everything the scripts need.
estimate <- function(d, dep = "dl_cpi", K = 4, controls = CONTROLS, fx_prefix = "fx_l", drop_years = NULL, drop_quarters = NULL,
                     start_row = NULL) {
  lagvars <- paste0(fx_prefix, 0:K)
  vars <- c(dep, lagvars, controls)
  keep <- d$in_sample
  if (!is.null(start_row)) keep <- keep | (seq_len(nrow(d)) >= start_row & d$quarter <= "2025Q4")
  if (!is.null(drop_years)) keep <- keep & !(substr(d$quarter, 1, 4) %in% as.character(drop_years))
  if (!is.null(drop_quarters)) keep <- keep & !(d$quarter %in% drop_quarters)
  dd <- d[keep & stats::complete.cases(d[, vars]), ]
  f <- as.formula(paste(dep, "~", paste(c(lagvars, controls), collapse = " + ")))
  fit <- lm(f, data = dd)
  V <- NeweyWest(fit, lag = NW_LAGS, prewhite = FALSE, adjust = TRUE)
  b <- coef(fit)[lagvars]; Vb <- V[lagvars, lagvars, drop = FALSE]
  tcrit <- qt(0.975, df.residual(fit))
  tab <- data.frame(lag = 0:K, coef = as.numeric(b), se = sqrt(diag(Vb)))
  tab$ci_lo <- tab$coef - tcrit * tab$se; tab$ci_hi <- tab$coef + tcrit * tab$se
  tab$t <- tab$coef / tab$se; tab$p <- 2 * pt(-abs(tab$t), df.residual(fit))
  contrast <- function(h) { w <- c(rep(1, h + 1), rep(0, K - h)); est <- sum(w * b); se <- sqrt(as.numeric(t(w) %*% Vb %*% w)); c(est, se) }
  cum <- t(sapply(0:K, contrast))
  cumdf <- data.frame(horizon = 0:K, cumulative = cum[, 1], se = cum[, 2])
  cumdf$ci_lo <- cumdf$cumulative - tcrit * cumdf$se; cumdf$ci_hi <- cumdf$cumulative + tcrit * cumdf$se
  list(fit = fit, V = V, table = tab, cum = cumdf, total = cumdf[K + 1, ], peak = which.max(tab$coef) - 1, n = nrow(dd), data = dd, K = K)
}
