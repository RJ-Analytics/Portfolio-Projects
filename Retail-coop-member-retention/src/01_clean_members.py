"""Step 1 - clean the membership table.

Input : data/raw/members.csv, data/raw/stores.csv
Output: data/processed/members_clean.csv, reports/cleaning_log_members.csv
"""
import re
import pandas as pd
from config import RAW, PROCESSED, ROOT, DATA_END
from utils import parse_mixed_date, clean_name, normalise_phone

log = []


def note(step, detail, n):
    log.append({"step": step, "detail": detail, "rows_affected": int(n)})
    print(f"[{step}] {detail}: {int(n):,}")


raw = pd.read_csv(RAW / "members.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / "stores.csv")
m = raw.copy()
for c in m.columns:                       # trim every text column first
    m[c] = m[c].str.strip()
note("load", "raw membership rows", len(m))

# --- 1. Duplicates ---------------------------------------------------------
# Duplicate rows share member_id but differ in name case/spacing/phone prefix,
# so de-duplicate on the key, not on the whole row. Keep the first record.
dups = m.member_id.duplicated().sum()
m = m.drop_duplicates("member_id", keep="first").copy()
note("dedupe", "duplicate member_id rows dropped", dups)

# --- 2. Names --------------------------------------------------------------
before = m.full_name.copy()
m["full_name"] = m.full_name.map(clean_name)
note("names", "names changed by cleaning", (before != m.full_name).sum())

# --- 3. Gender -------------------------------------------------------------
g = m.gender.str.lower().map({"f": "F", "female": "F", "m": "M", "male": "M"})
note("gender", "non-standard labels remapped", (m.gender != g.fillna("")).sum())
m["gender"] = g.fillna("Unknown")

# --- 4. Dates --------------------------------------------------------------
m["date_of_birth"] = parse_mixed_date(m.date_of_birth)
bad_dob = (m.date_of_birth == "1900-01-01") | (m.date_of_birth > DATA_END)
note("dob", "placeholder (1900) or future DOB set to missing", bad_dob.sum())
m.loc[bad_dob, "date_of_birth"] = pd.NaT
m["join_date"] = parse_mixed_date(m.join_date)
note("join_date", "blank join dates (filled later from first purchase)", m.join_date.isna().sum())
age = (pd.Timestamp(DATA_END) - m.date_of_birth).dt.days / 365.25
m["age_at_2025_end"] = age.round(1)
m.loc[(m.age_at_2025_end < 16) | (m.age_at_2025_end > 100), "age_at_2025_end"] = pd.NA

# --- 5. Contact details ----------------------------------------------------
m["phone"] = m.phone.map(normalise_phone)
m["has_valid_phone"] = m.phone.notna()
note("phone", "blank or too-short phones set to missing", (~m.has_valid_phone).sum())
email_ok = m.email.str.match(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$", na=False)
m["has_valid_email"] = email_ok
m.loc[~email_ok, "email"] = pd.NA
note("email", "blank or malformed emails set to missing", (~email_ok).sum())

# --- 6. District: fix typos, then fall back to the home store's district ----
fix = {"kampla": "Kampala", "wakisso": "Wakiso"}
d = m.district.str.strip().str.lower().replace(fix).str.title().replace("", pd.NA)
note("district", "typos / casing repaired", (d.fillna("") != m.district).sum())
store_district = m.home_store_id.map(stores.set_index("store_id").district)
n_blank = d.isna().sum()
m["district_imputed"] = d.isna()
m["district"] = d.fillna(store_district)
note("district", "blank districts imputed from home store", n_blank)

# --- 7. Categoricals -------------------------------------------------------
ch = m.join_channel.str.lower().str.replace("-", " ").map({
    "in store": "In-store", "referral": "Referral", "online": "Online",
    "event": "Event", "employer scheme": "Employer scheme", "employer": "Employer scheme"})
note("channel", "variants mapped / blanks set to Unknown", (m.join_channel != ch.fillna("")).sum())
m["join_channel"] = ch.fillna("Unknown")
m["membership_tier"] = m.membership_tier.str.title()

opt = m.marketing_opt_in.str.lower().map({"y": True, "yes": True, "1": True, "true": True,
                                          "n": False, "no": False, "0": False, "false": False})
m["marketing_opt_in"] = opt           # blank stays missing (we do not guess consent)

# --- 8. Household size: 0, 25, 99 are impossible ----------------------------
hh = pd.to_numeric(m.household_size, errors="coerce")
bad_hh = (hh < 1) | (hh > 12)
note("household", "impossible household sizes set to missing", bad_hh.sum())
m["household_size"] = hh.mask(bad_hh)

m = m.rename(columns={"crm_status": "crm_status_raw"})
m["referred_by_member_id"] = m.referred_by_member_id.replace("", pd.NA)

cols = ["member_id", "full_name", "gender", "date_of_birth", "age_at_2025_end", "phone",
        "has_valid_phone", "email", "has_valid_email", "district", "district_imputed",
        "home_store_id", "join_date", "join_channel", "referred_by_member_id",
        "household_size", "membership_tier", "marketing_opt_in", "crm_status_raw"]
m = m[cols]
m.to_csv(PROCESSED / "members_clean.csv", index=False)
pd.DataFrame(log).to_csv(ROOT / "reports" / "cleaning_log_members.csv", index=False)
print(f"\nSaved {len(m):,} unique members -> data/processed/members_clean.csv")
