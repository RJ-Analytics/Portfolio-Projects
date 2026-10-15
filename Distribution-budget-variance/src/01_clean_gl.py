"""Step 1 - clean the two general-ledger exports (legacy 2024 + ERP 2025) into one tidy table.

Input : data/raw/gl_exports/*.csv, chart_of_accounts.csv, account_budget_map.csv
Output: data/processed/gl_clean.csv   (every ledger line, cleaned and flagged)
        data/processed/gl_pnl.csv     (revenue, cost-of-sales and operating-expense lines only)
        reports/cleaning_log_gl.csv   (every step with counts)
        reports/tables/journal_exceptions.csv
"""
import re
import numpy as np
import pandas as pd
from config import (RAW, PROCESSED, REPORTS, TABLES, BALANCE_TOLERANCE, SUSPENSE_ACCOUNT, RETIRED_ACCOUNT_RULES,
                    SUSPENSE_KEYWORDS, UNALLOCATED_DEFAULT_LINE, CITY_TO_DEPOT, HQ_ONLY_LINES)
from utils import parse_mixed_date, to_number, account_digits, depot_id, clean_text

log = []


def note(step, detail, n, ugx=None):
    log.append({"step": step, "detail": detail, "rows_affected": int(n), "ugx_affected": None if ugx is None else int(round(ugx))})
    extra = "" if ugx is None else f"  (UGX {ugx / 1e6:,.1f}m)"
    print(f"[{step}] {detail}: {int(n):,}{extra}")


rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)

# --- 1. Harmonise the two schemas ----------------------------------------------------------
leg = rd(RAW / "gl_exports" / "gl_2024_legacy.csv")
erp = rd(RAW / "gl_exports" / "gl_2025_erp.csv")

legacy = pd.DataFrame({
    "journal_id": leg.JNL_NO.str.strip(),
    "line_no": pd.to_numeric(leg.LINE),
    "posting_date": parse_mixed_date(leg.DATE),
    "period": pd.NA,                                       # the legacy system has no accounting-period field
    "journal_type": leg.TYPE.str.strip(),
    "account_code": account_digits(leg.ACCOUNT),
    "depot_id": depot_id(leg.BRANCH),
    "cost_centre": leg.CC.str.strip(),
    "narration": leg.DESCRIPTION,
    "debit": to_number(leg.DR),
    "credit": to_number(leg.CR),
    "counterparty": leg.PARTY,
    "source_file": "gl_2024_legacy.csv",
})
note("schema", "legacy 2024 rows read", len(legacy))
assert legacy.posting_date.notna().all(), "unparsed dates in legacy file"
n_iso = (leg.DATE.str.match(r"^\d{4}-\d{2}-\d{2}$")).sum()
n_mon = (leg.DATE.str.match(r"^\d{1,2}-[A-Za-z]{3}-\d{4}$")).sum()
note("dates", "legacy lines with ISO dates (rest dd/mm/yyyy)", n_iso)
note("dates", "legacy lines with dd-Mon-yyyy dates", n_mon)
n_var = (~leg.ACCOUNT.str.match(r"^\d-\d{3}$")).sum()
note("accounts", "legacy account codes with stray spaces or missing hyphen, normalised to 4 digits", n_var)

# negative debits written in brackets -> credits
neg = legacy.debit < 0
note("signs", "legacy debits shown as (negative) moved to the credit column", neg.sum(), legacy.loc[neg, "debit"].abs().sum())
legacy.loc[neg, "credit"] = legacy.loc[neg, "debit"].abs()
legacy.loc[neg, "debit"] = np.nan

erp_c = pd.DataFrame({
    "journal_id": erp.journal_id.str.strip(),
    "line_no": pd.to_numeric(erp.line_no),
    "posting_date": parse_mixed_date(erp.posting_date),
    "period": erp.period.str.strip(),
    "journal_type": erp.journal_type.str.strip(),
    "account_code": account_digits(erp.account_code),
    "depot_id": depot_id(erp.depot_id),
    "cost_centre": erp.cost_centre.str.strip(),
    "narration": erp.narration,
    "debit": to_number(erp.debit_ugx),
    "credit": to_number(erp.credit_ugx),
    "counterparty": erp.counterparty,
    "source_file": "gl_2025_erp.csv",
})
note("schema", "ERP 2025 rows read", len(erp_c))
gl = pd.concat([legacy, erp_c], ignore_index=True)
gl[["debit", "credit"]] = gl[["debit", "credit"]].fillna(0.0)
note("union", "rows after unioning both exports", len(gl))

# --- 2. Text hygiene -------------------------------------------------------------------------
gl["narration"] = clean_text(gl.narration)
gl["counterparty"] = clean_text(gl.counterparty)
gl["cost_centre"] = gl.cost_centre.replace("", pd.NA)

# --- 3. Duplicates: de-duplicate on the key (journal_id, line_no) -------------------------------
raw_cols = ["journal_id", "line_no", "posting_date", "journal_type", "account_code", "depot_id", "narration",
            "debit", "credit"]
n_key = gl.duplicated(["journal_id", "line_no"]).sum()
n_num = gl.duplicated(["journal_id", "line_no", "posting_date", "account_code", "debit", "credit"]).sum()
assert n_key == n_num, "a duplicated key carries different amounts: investigate before dropping"
n_text = gl.duplicated(raw_cols + ["counterparty"]).sum()
dup_amt = gl.loc[gl.duplicated(["journal_id", "line_no"], keep="first"), ["debit", "credit"]].sum().sum()
note("dedupe", "duplicate (journal_id, line_no) rows dropped; all identical in date, account and amount", n_key, dup_amt)
note("dedupe", "...of which also identical in every text field (the rest differ only in case or spacing)", n_text)
gl = gl.drop_duplicates(["journal_id", "line_no"], keep="first").reset_index(drop=True)
assert not gl.duplicated(["journal_id", "line_no"]).any()

# --- 4. Chart of accounts and budget-line mapping ---------------------------------------------
coa = pd.read_csv(RAW / "chart_of_accounts.csv")
amap = pd.read_csv(RAW / "account_budget_map.csv")
not_in_coa = ~gl.account_code.isin(coa.account_code)
note("accounts", "lines on accounts that are not in the chart (retired 6330)", not_in_coa.sum(), gl.loc[not_in_coa, "debit"].sum())
unknown = set(gl.loc[not_in_coa, "account_code"].unique()) - set(RETIRED_ACCOUNT_RULES)
assert not unknown, f"unmapped accounts with no rule: {unknown}"

gl = gl.merge(amap[["account_code", "budget_line_id", "report_section", "operating_flag"]], on="account_code", how="left")
gl["reclass_method"] = ""
sect = lambda a: {1: "Balance sheet", 2: "Balance sheet", 4: "Revenue", 5: "Cost of sales", 6: "Operating expense",
                  7: "Non-operating", 8: "Tax"}[int(a) // 1000]
gl["report_section"] = gl.account_code.map(sect)

for acct, line in RETIRED_ACCOUNT_RULES.items():
    m = gl.account_code == acct
    gl.loc[m, "budget_line_id"] = line
    gl.loc[m, "reclass_method"] = "retired_account_rule"
    note("accounts", f"account {acct} (retired) mapped to budget line {line}", m.sum(), gl.loc[m, "debit"].sum())

# Suspense (6999): reclassify from the narration, otherwise park in sundry and flag it
sus = gl.account_code == SUSPENSE_ACCOUNT
note("suspense", "lines posted to suspense 6999", sus.sum(), gl.loc[sus, "debit"].sum() - gl.loc[sus, "credit"].sum())
low = gl.narration.str.lower()
for pattern, line in SUSPENSE_KEYWORDS:
    m = sus & (gl.reclass_method == "") & low.str.contains(pattern, regex=True, na=False)
    gl.loc[m, "budget_line_id"] = line
    gl.loc[m, "reclass_method"] = "suspense_keyword"
    note("suspense", f"  reclassified to {line} by keyword '{pattern}'", m.sum(), gl.loc[m, "debit"].sum())
rest = sus & (gl.reclass_method == "")
gl.loc[rest, "budget_line_id"] = UNALLOCATED_DEFAULT_LINE
gl.loc[rest, "reclass_method"] = "suspense_default"
note("suspense", f"  no usable keyword, parked in {UNALLOCATED_DEFAULT_LINE} and flagged", rest.sum(), gl.loc[rest, "debit"].sum())
gl.loc[gl.report_section == "Operating expense", "operating_flag"] = "Y"
assert gl.loc[gl.report_section.isin(["Revenue", "Cost of sales", "Operating expense"]), "budget_line_id"].notna().all()

# --- 5. Journal balance: every journal must have debits = credits --------------------------------
j = gl.groupby("journal_id").agg(dr=("debit", "sum"), cr=("credit", "sum"), n_lines=("line_no", "size"))
j["imbalance"] = j.dr - j.cr
bad = j[j.imbalance.abs() > BALANCE_TOLERANCE]
note("balance", "journals that do not balance before repair", len(bad))
gl = gl.merge(j[["cr", "n_lines"]].rename(columns={"cr": "j_credit", "n_lines": "j_lines"}), left_on="journal_id", right_index=True)
is_exp = (gl.account_code >= 6000) & (gl.account_code < 7000) & (gl.debit > 0)
tenx = is_exp & (gl.j_lines == 2) & ((gl.debit - 10 * gl.j_credit).abs() <= BALANCE_TOLERANCE) & gl.journal_id.isin(bad.index)
gl["flag_tenx_fixed"] = tenx
note("balance", "expense debits keyed 10x too high (journal balances when divided by 10); corrected", tenx.sum(),
     (gl.loc[tenx, "debit"] * 0.9).sum())
gl.loc[tenx, "debit"] = gl.loc[tenx, "debit"] / 10

j2 = gl.groupby("journal_id").agg(dr=("debit", "sum"), cr=("credit", "sum"), n_lines=("line_no", "size"))
j2["imbalance"] = j2.dr - j2.cr
bad2 = j2[j2.imbalance.abs() > BALANCE_TOLERANCE]
single = bad2[bad2.n_lines == 1]
assert len(bad2) == len(single), "unexplained unbalanced journals remain"
gl["flag_missing_contra"] = gl.journal_id.isin(single.index)
note("balance", "journals still out of balance: contra (payables) line missing from the export; expense side kept", len(single),
     single.imbalance.abs().sum())
exc = pd.concat([
    bad.assign(issue="not balanced; fixed" ).loc[bad.index.isin(gl.loc[tenx, "journal_id"])][["imbalance", "n_lines", "issue"]],
    single.assign(issue="contra line missing; flagged")[["imbalance", "n_lines", "issue"]]]).reset_index()
exc.to_csv(TABLES / "journal_exceptions.csv", index=False)
gl = gl.drop(columns=["j_credit", "j_lines"])

# --- 6. Accounting period and cut-off -------------------------------------------------------------
pd_month = gl.posting_date.dt.strftime("%Y-%m")
gl["period"] = gl.period.astype("string").fillna(pd_month)
shift = gl.period != pd_month
gl["flag_period_shift"] = shift
note("period", "lines whose accounting period is later than the posting month (kept: period is the source of truth)",
     shift.sum(), gl.loc[shift & (gl.report_section == "Operating expense"), "debit"].sum())
catch = gl.narration.str.extract(r"catch-up posting, system down (\d{2}/\d{2}/\d{4})", flags=re.I)[0]
cu = catch.notna()
orig = pd.to_datetime(catch[cu], format="%d/%m/%Y")
fix = cu & (gl.period != gl.posting_date.dt.strftime("%Y-%m"))
gl.loc[cu, "period"] = orig.dt.strftime("%Y-%m")
gl["flag_cutoff_fix"] = cu & (gl.period != pd_month)
rev_cut = gl.loc[gl.flag_cutoff_fix & (gl.report_section == "Revenue"), "credit"].sum()
note("period", "sales catch-up journals moved back to the month the sales happened (system outage cut-off)",
     gl.flag_cutoff_fix.sum(), rev_cut)
gl["fiscal_year"] = gl.period.str[:4].astype(int)
gl["quarter"] = gl.fiscal_year.astype(str) + " Q" + ((gl.period.str[5:7].astype(int) - 1) // 3 + 1).astype(str)

# --- 7. Depot: fill blanks (whole journals were exported without a branch) -----------------------
blank = gl.depot_id.isna()
note("depot", "lines with no depot", blank.sum())
gl["depot_method"] = np.where(blank, "", "given")
jd = gl.loc[~blank].groupby("journal_id").depot_id.first()
m = blank & gl.journal_id.isin(jd.index)
gl.loc[m, "depot_id"] = gl.loc[m, "journal_id"].map(jd); gl.loc[m, "depot_method"] = "other_line_in_journal"
note("depot", "  filled from another line of the same journal", m.sum())
city = gl.narration.str.lower().str.extract(r"(kampala|jinja|mbarara|gulu)", expand=False).map(CITY_TO_DEPOT)
m = gl.depot_id.isna() & city.notna()
gl.loc[m, "depot_id"] = city[m]; gl.loc[m, "depot_method"] = "narration_city"
note("depot", "  filled from the city named in the narration", m.sum())
m = gl.depot_id.isna() & gl.budget_line_id.isin(HQ_ONLY_LINES)
gl.loc[m, "depot_id"] = "KLA"; gl.loc[m, "depot_method"] = "hq_only_line"
note("depot", "  filled as Kampala because the line is only ever budgeted centrally", m.sum())
m = gl.depot_id.isna()
gl.loc[m, "depot_id"] = "UNA"; gl.loc[m, "depot_method"] = "unallocated"
oe = m & (gl.report_section == "Operating expense")
amt_unalloc = (gl.loc[oe, "debit"] - gl.loc[oe, "credit"]).sum()
note("depot", "  no hint anywhere: depot set to UNA (unallocated); step 4 spreads these pro rata by line and month", m.sum(), amt_unalloc)

# --- 8. Signed P&L amount, cost positive / revenue positive -----------------------------------------
gl["pnl_amount_ugx"] = np.where(gl.report_section == "Revenue", gl.credit - gl.debit,
                        np.where(gl.report_section.isin(["Cost of sales", "Operating expense", "Non-operating", "Tax"]),
                                 gl.debit - gl.credit, np.nan))
gl = gl.rename(columns={"debit": "debit_ugx", "credit": "credit_ugx"})
cols = ["journal_id", "line_no", "source_file", "posting_date", "period", "fiscal_year", "quarter", "journal_type",
        "account_code", "report_section", "budget_line_id", "depot_id", "cost_centre", "narration", "counterparty",
        "debit_ugx", "credit_ugx", "pnl_amount_ugx", "flag_tenx_fixed", "flag_missing_contra", "flag_period_shift",
        "flag_cutoff_fix", "reclass_method", "depot_method"]
gl = gl[cols].sort_values(["posting_date", "journal_id", "line_no"]).reset_index(drop=True)
gl.to_csv(PROCESSED / "gl_clean.csv", index=False)
pnl = gl[gl.report_section.isin(["Revenue", "Cost of sales", "Operating expense"])].copy()
pnl.to_csv(PROCESSED / "gl_pnl.csv", index=False)
note("output", "clean ledger lines written", len(gl))
note("output", "P&L lines (revenue, cost of sales, operating expense) written", len(pnl))

# --- 9. Sanity: trial balance still balances ------------------------------------------------------------
tb = gl[~gl.flag_missing_contra]
assert abs(tb.debit_ugx.sum() - tb.credit_ugx.sum()) < 5, "trial balance does not balance"
pd.DataFrame(log).to_csv(REPORTS / "cleaning_log_gl.csv", index=False)
print("\nTrial balance (excluding journals with a missing contra line) balances.")
