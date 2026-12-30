# %%
# Fetch Census 2021 usual-resident population by LSOA, for Figure 2's
# catchment analysis (how many residents gain NEW step-free access from an
# upgrade). Source: nomis (nomisweb.co.uk), the official ONS/government
# labour-market-and-census statistics API -- dataset NM_2021_1, which is
# Census 2021's "Number of usual residents in households and communal
# establishments" (TS001), queried at LSOA level (geography type 151) for
# ALL of England & Wales, not just London -- this replaces an earlier,
# London-only population source, because Figure 2 also covers 5 Central
# line stations (Chigwell, Debden, Epping, Loughton, Theydon Bois) that sit
# in Essex, outside Greater London.
#
# Query parameters (verified interactively against the live API, not
# assumed): measures=20100 is "Value" (the actual count, not a percentage);
# c2021_restype_3=0 is "Total: All usual residents" (not split by residence
# type). The API caps each response at 25,000 rows regardless of the true
# total, so this pages with recordoffset.
from datetime import date
from pathlib import Path

import pandas as pd
import requests
import truststore

truststore.inject_into_ssl()

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
PROC_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROC_DIR.mkdir(parents=True, exist_ok=True)
TODAY = date.today().isoformat()

BASE_URL = "https://www.nomisweb.co.uk/api/v01/dataset/NM_2021_1.data.csv"
PARAMS = {"geography": "TYPE151", "measures": "20100", "c2021_restype_3": "0"}
PAGE_SIZE = 25_000

# %%
# --- Page through the API, accumulating raw CSV text ------------------------
pages = []
offset = 0
expected_count = None
while True:
    params = dict(PARAMS)
    if offset:
        params["recordoffset"] = offset
    resp = requests.get(BASE_URL, params=params, timeout=60)
    resp.raise_for_status()
    df_page = pd.read_csv(pd.io.common.StringIO(resp.text))
    pages.append(df_page)
    if expected_count is None:
        expected_count = int(df_page["RECORD_COUNT"].iloc[0])
        print(f"API reports {expected_count} total LSOA records.")
    print(f"  offset {offset}: got {len(df_page)} rows")
    offset += len(df_page)
    if offset >= expected_count:
        break

raw_all = pd.concat(pages, ignore_index=True)
print(f"\nFetched {len(raw_all)} rows in total.")

raw_path = RAW_DIR / f"nomis_lsoa_population_2021_{TODAY}.csv"
raw_all.to_csv(raw_path, index=False)
print(f"Wrote raw combined response -> {raw_path}")

# %%
# --- Keep just what we need: LSOA code and the population count -------------
lsoa_population = raw_all[["GEOGRAPHY_CODE", "GEOGRAPHY_NAME", "OBS_VALUE"]].rename(
    columns={
        "GEOGRAPHY_CODE": "lsoa_code",
        "GEOGRAPHY_NAME": "lsoa_name",
        "OBS_VALUE": "population_2021",
    }
)
print(lsoa_population.head())

# %%
# --- Checks: expected row count, missing values, duplicates, and a ----------
# --- plausibility check against England & Wales's known Census 2021 --------
# --- population (~59.6 million, per ONS's own headline release) ------------
n_missing = lsoa_population["population_2021"].isna().sum()
n_dupes = lsoa_population["lsoa_code"].duplicated().sum()
grand_total = lsoa_population["population_2021"].sum()

print(f"Row count: {len(lsoa_population)} (expected {expected_count})")
print(f"Missing population values: {n_missing}")
print(f"Duplicate LSOA codes: {n_dupes}")
print(f"Grand total population across all LSOA rows: {grand_total:,.0f}")

if len(lsoa_population) != expected_count:
    raise RuntimeError(
        f"Got {len(lsoa_population)} rows but the API reported "
        f"{expected_count} -- stopping rather than using an incomplete set."
    )
if n_missing:
    raise RuntimeError(f"{n_missing} LSOA(s) have a missing population value -- stopping.")
if n_dupes:
    raise RuntimeError(f"{n_dupes} duplicate LSOA code(s) -- stopping.")
if not (58_000_000 <= grand_total <= 61_000_000):
    raise RuntimeError(
        f"Grand total {grand_total:,.0f} is outside the plausible range for "
        f"England & Wales's Census 2021 population (~59.6m) -- stopping "
        f"rather than using a total that looks wrong."
    )

# %%
out_path = PROC_DIR / "lsoa_population_2021.csv"
lsoa_population.to_csv(out_path, index=False)
print(f"\nWrote {out_path}")
