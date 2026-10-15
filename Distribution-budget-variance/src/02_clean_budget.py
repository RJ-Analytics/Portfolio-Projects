"""Step 2 - turn the two hand-built wide budget sheets into one tidy long table.

Input : data/raw/budget/budget_FY2024.csv, budget_FY2025.csv, budget_drivers.csv, budget_lines.csv
Output: data/processed/budget_clean.csv   (fiscal_year, period, depot_id, budget_line_id, budget_ugx)
        data/processed/drivers_budget.csv (period, depot_id, driver, qty)
        reports/cleaning_log_budget.csv
"""
import re
import numpy as np
import pandas as pd
from config import RAW, PROCESSED, REPORTS, FISCAL_YEARS
from utils import to_number, depot_id

log = []


def note(step, detail, n):
    log.append({"step": step, "detail": detail, "rows_affected": int(n)})
    print(f"[{step}] {detail}: {int(n):,}")


lines = pd.read_csv(RAW / "budget_lines.csv")
norm = lambda x: re.sub(r"[^a-z0-9]", "", str(x).lower())
name_to_id = {norm(n): i for n, i in zip(lines.budget_line, lines.budget_line_id)}
# the FY2024 sheet used older labels; these aliases are the only manual mapping in the project
ALIASES = {"fuel": "FUEL", "vehiclerepairs": "REP", "transporthire3rdparty": "THIRD", "rent": "RENT", "utilities": "UTIL",
           "marketingpromotions": "PROMO", "casuallabour": "LAB", "security": "SEC", "salaries": "SAL", "nssf": "NSF",
           "overtimeallowances": "ALW", "fuelfleet": "FUEL"}
name_to_id.update(ALIASES)

frames = []
for fy in FISCAL_YEARS:
    raw = pd.read_csv(RAW / "budget" / f"budget_FY{fy}.csv", header=None, dtype=str, keep_default_na=False)
    h = raw.index[raw[0].str.strip() == "Section"][0]
    df = raw.iloc[h + 1:].copy()
    df.columns = [c.strip() for c in raw.iloc[h]]
    months = [c for c in df.columns if re.match(r"^[A-Z][a-z]{2}-\d{2}$", c)]
    note("layout", f"FY{fy}: title rows above the header skipped", h)
    df = df[~df["Section"].str.startswith("Note")]
    df = df[(df[months + ["FY total"]] != "").any(axis=1)].copy()

    # control totals are embedded in the data block: keep them for a cross-check, then drop them
    is_total = df["Budget line"].str.match(r"^(Total |TOTAL )", na=False)
    controls = df[is_total].copy()
    note("layout", f"FY{fy}: embedded subtotal / total rows set aside as control totals", is_total.sum())
    df = df[~is_total].copy()

    # merged-cell look-alikes: Section and Budget line are only filled on the first row of each block
    df["Section"] = df["Section"].replace("", pd.NA).ffill().str.replace(r"^Opex: ", "", regex=True)
    df["Budget line"] = df["Budget line"].replace("", pd.NA).ffill()
    note("layout", f"FY{fy}: blank Section / Budget line cells filled down", (raw.iloc[h + 1:][1] == "").sum())

    df["budget_line_id"] = df["Budget line"].map(lambda x: name_to_id.get(norm(x)))
    miss = df[df.budget_line_id.isna()]["Budget line"].unique()
    assert len(miss) == 0, f"unmapped budget line names: {miss}"
    renamed = (df["Budget line"].map(norm) != df.budget_line_id.map(
        lambda i: norm(lines.set_index("budget_line_id").budget_line[i]))).groupby(df["Budget line"]).first().sum()
    note("names", f"FY{fy}: budget-line labels that differ from the standard name (mapped by alias)", renamed)
    df["depot_id"] = depot_id(df["Depot"])
    assert df.depot_id.notna().all()
    for c in months + ["FY total"]:
        df[c] = to_number(df[c])
    # check 1: months add up to the sheet's own FY total
    gap = (df[months].sum(axis=1) - df["FY total"]).abs()
    assert (gap <= 12).all(), f"row total differs from sum of months by up to {gap.max()}"  # each month is rounded to whole UGX
    # check 2: depot rows add up to the embedded subtotal rows
    ctrl = controls[controls["Budget line"].str.startswith("Total ")].copy()
    long = df.melt(id_vars=["budget_line_id", "depot_id"], value_vars=months, var_name="mon", value_name="budget_ugx")
    long["period"] = pd.to_datetime(long.mon, format="%b-%y").dt.strftime("%Y-%m")
    long["fiscal_year"] = fy
    # control-total reconciliation by line
    sheet_tot = {r["Budget line"].replace("Total ", "", 1): to_number(pd.Series([r["FY total"]])).iloc[0] for _, r in ctrl.iterrows()}
    mine = df.groupby("Budget line")["FY total"].sum()
    for k, v in sheet_tot.items():
        assert abs(mine.get(k, np.nan) - v) <= 60, f"FY{fy}: {k} depot rows {mine.get(k)} vs sheet total {v}"
    grand = controls[controls["Budget line"].str.startswith("TOTAL")]
    opx = df[df.budget_line_id.isin(lines[lines.section == "Operating expense"].budget_line_id)]["FY total"].sum()
    g_val = to_number(grand["FY total"]).iloc[0]
    assert abs(opx - g_val) <= 400, f"FY{fy}: opex rows {opx} vs sheet grand total {g_val}"
    note("checks", f"FY{fy}: line subtotals and the operating-expense grand total reconcile to the sheet's own control totals", len(sheet_tot) + 1)
    frames.append(long[["fiscal_year", "period", "depot_id", "budget_line_id", "budget_ugx"]])

budget = pd.concat(frames, ignore_index=True)
budget = budget[budget.budget_ugx.fillna(0) != 0].reset_index(drop=True)
assert not budget.duplicated(["period", "depot_id", "budget_line_id"]).any()
budget.to_csv(PROCESSED / "budget_clean.csv", index=False)
note("output", "tidy budget rows (non-zero line x depot x month)", len(budget))
for fy in FISCAL_YEARS:
    b = budget[budget.fiscal_year == fy].merge(lines[["budget_line_id", "section"]], on="budget_line_id")
    print(f"   FY{fy} budget (UGX m): " + ", ".join(f"{s} {v / 1e6:,.1f}" for s, v in b.groupby("section").budget_ugx.sum().items()))

# --- budget drivers (quantities) -------------------------------------------------------------------------
dr = pd.read_csv(RAW / "budget" / "budget_drivers.csv").rename(columns={"month": "period", "budget_qty": "qty"})
cases = dr[dr.driver.str.startswith("cases_")].groupby(["period", "depot_id"], as_index=False).qty.sum().assign(driver="cases_sold")
rev = budget[budget.budget_line_id.str.startswith("REV-")].groupby(["period", "depot_id"], as_index=False).budget_ugx.sum()
rev = rev.rename(columns={"budget_ugx": "qty"}).assign(driver="net_sales_ugx")
drivers = pd.concat([dr, cases, rev], ignore_index=True)[["period", "depot_id", "driver", "qty"]]
drivers.to_csv(PROCESSED / "drivers_budget.csv", index=False)
note("output", "budget driver rows (cases by category, total cases, net sales, fuel litres, km)", len(drivers))
pd.DataFrame(log).to_csv(REPORTS / "cleaning_log_budget.csv", index=False)
