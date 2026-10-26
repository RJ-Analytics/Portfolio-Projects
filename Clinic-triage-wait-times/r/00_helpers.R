suppressPackageStartupMessages({ library(ggplot2) })
args_root <- function() { a <- commandArgs(FALSE); f <- sub("--file=", "", a[grep("--file=", a)]); normalizePath(file.path(dirname(f), "..")) }
ROOT <- args_root()
PROC <- file.path(ROOT, "data", "processed"); TAB <- file.path(ROOT, "reports", "tables"); FIG <- file.path(ROOT, "reports", "figures"); TBL <- file.path(ROOT, "tableau")
CHANGE_WEEK <- 19      # first week of the new triage rule (Monday 9 June 2025)
B_BOOT <- 2000
load_visits <- function() { v <- read.csv(file.path(PROC, "visits_clean.csv"), stringsAsFactors = FALSE); v$left_before_seen <- as.integer(v$left_before_seen %in% c(TRUE, "True", "TRUE", 1)); v }
load_weekly <- function() read.csv(file.path(PROC, "weekly_metrics.csv"), stringsAsFactors = FALSE)
theme_clinic <- function() theme_minimal(base_size = 11) + theme(plot.title = element_text(face = "bold"), panel.grid.minor = element_blank(), legend.position = "bottom")
COL <- c(Booked = "#0F4C5C", `Walk-in` = "#E36414", All = "#8C8C8C")
