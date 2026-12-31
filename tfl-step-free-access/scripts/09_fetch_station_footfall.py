# %%
# Fetch TfL's station footfall data for Figure 3 (how busy are the
# candidates, and how has that changed) -- real, measured daily gateline
# tap counts per station, 2019 through 2026 year-to-date.
#
# Source: TfL's "Network demand data" page links render client-side (same
# as the TfL terms page hit in Figure 1), so the real CSV URLs were found by
# reading the page's embedded JSON directly, not guessed:
#   https://crowding.data.tfl.gov.uk/Network%20Demand/StationFootfall_<year>.csv
#
# One file per year 2019-2024, plus a combined "2025_2026" file that
# actually spans 2025-01-01 to 2026-12-19 (verified interactively) -- split
# into separate 2025/2026 totals below rather than treated as one blob.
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

BASE_URL = "https://crowding.data.tfl.gov.uk/Network%20Demand/"
# (file-name-on-server, label used for the raw copy we keep)
FILES = [
    ("StationFootfall_2019.csv", "2019"),
    ("StationFootfall_2020.csv", "2020"),
    ("StationFootfall_2021.csv", "2021"),
    ("StationFootfall_2022.csv", "2022"),
    ("StationFootfall_2023.csv", "2023"),
    ("StationFootfall_2024.csv", "2024"),
    ("StationFootfall_2025_2026%20.csv", "2025_2026"),
]

# %%
# --- Download every file, keep a raw copy, and check basic shape ----------
raw_frames = {}
for server_name, label in FILES:
    resp = requests.get(BASE_URL + server_name, timeout=120)
    resp.raise_for_status()
    raw_path = RAW_DIR / f"tfl_station_footfall_{label}.csv"
    raw_path.write_bytes(resp.content)
    # The 2019 file's header carries a BOM and a differently-cased
    # day-of-week column -- utf-8-sig handles the BOM; we don't use that
    # column anyway, so the casing difference doesn't matter.
    df = pd.read_csv(raw_path, encoding="utf-8-sig")
    raw_frames[label] = df
    print(f"{label}: {len(df):,} rows, {df['Station'].nunique()} unique stations, "
          f"dates {df['TravelDate'].min()}-{df['TravelDate'].max()}")

# %%
# --- Split the combined 2025/2026 file into two real calendar years -------
combined = raw_frames.pop("2025_2026")
combined["TravelDate"] = combined["TravelDate"].astype(str)
for year in ("2025", "2026"):
    year_df = combined[combined["TravelDate"].str.startswith(year)]
    raw_frames[year] = year_df
    n_dates = year_df["TravelDate"].nunique()
    print(f"{year} (split from combined file): {len(year_df):,} rows, {n_dates} distinct dates")

# %%
# --- Check: every date in the combined file landed in exactly one of the --
# --- two years, and 2025 is a full year while 2026 is year-to-date --------
n_2025_dates = raw_frames["2025"]["TravelDate"].nunique()
n_2026_dates = raw_frames["2026"]["TravelDate"].nunique()
n_total_dates = combined["TravelDate"].nunique()
print(f"2025: {n_2025_dates} dates, 2026: {n_2026_dates} dates, combined had {n_total_dates}")

if n_2025_dates + n_2026_dates != n_total_dates:
    raise RuntimeError(
        f"Split dates ({n_2025_dates} + {n_2026_dates}) don't add up to the "
        f"combined file's {n_total_dates} -- stopping rather than silently "
        f"losing or double-counting days."
    )
if n_2025_dates != 365:
    raise RuntimeError(f"Expected 2025 to be a full 365-day year, got {n_2025_dates} -- stopping.")

# %%
# --- Aggregate: total entries+exits per station, per year -----------------
yearly_totals = []
for label, df in raw_frames.items():
    totals = (
        df.groupby("Station")[["EntryTapCount", "ExitTapCount"]]
        .sum()
        .assign(footfall=lambda d: d["EntryTapCount"] + d["ExitTapCount"])
        .reset_index()
    )
    totals["year"] = int(label)
    yearly_totals.append(totals[["Station", "year", "footfall"]])

footfall_all = pd.concat(yearly_totals, ignore_index=True)
print(f"\n{len(footfall_all)} (station, year) rows across {footfall_all['year'].nunique()} years")
footfall_all.head()

# %%
# --- Match our 101 Central/Piccadilly station names onto this file's ------
# --- plain names (no " Underground Station" suffix here) ------------------
stations = pd.read_csv(PROC_DIR / "step_free_status.csv")

NAME_OVERRIDES = {
    # our name -> footfall file's name, for cases the plain suffix-strip
    # doesn't resolve (checked by hand against the footfall file's station
    # list, same approach as Figure 1's Zenodo/TfL name matching). Found by
    # running this script once, inspecting the unmatched list it printed,
    # and cross-checking each against the raw footfall file's own station
    # names -- not guessed.
    "Earl's Court Underground Station": "Earls Court",
    # Our table's one "Hammersmith" row is naptan 940GZZLUHSD, lines =
    # Piccadilly only -- the District & Piccadilly gateline, not the
    # separate Circle/H&C "Hammersmith C&H" building the footfall file also
    # carries.
    "Hammersmith": "Hammersmith D&P",
    "Heathrow Airport Terminal 4": "Heathrow Terminal 4",
    "Heathrow Airport Terminal 5": "Heathrow Terminal 5",
    "Heathrow Terminals 2 & 3": "Heathrow Terminals 2&3",
    "King's Cross & St Pancras International": "Kings Cross St Pancras",
    "Shepherd's Bush": "Shepherds Bush",
    "St. Paul's Underground Station": "St Pauls",
}

def to_footfall_name(name: str) -> str:
    if name in NAME_OVERRIDES:
        return NAME_OVERRIDES[name]
    return name.replace(" Underground Station", "")

stations = stations.assign(footfall_name=stations["name"].map(to_footfall_name))

footfall_names = set(footfall_all["Station"].unique())
unmatched = stations[~stations["footfall_name"].isin(footfall_names)]
print(f"Unmatched candidate stations: {len(unmatched)}")
if len(unmatched):
    print(unmatched[["name", "footfall_name"]])
    raise RuntimeError(
        "Some candidate stations have no match in the footfall data -- "
        "stopping for a manual override decision rather than dropping them."
    )

# %%
# --- Build the final table: one row per (our station name, year) ----------
merged = stations[["naptan_id", "name", "footfall_name"]].merge(
    footfall_all, left_on="footfall_name", right_on="Station", how="left"
)
station_footfall = merged[["naptan_id", "name", "year", "footfall"]].sort_values(["name", "year"])

n_missing = station_footfall["footfall"].isna().sum()
print(f"Missing (station, year) footfall values: {n_missing}")
if n_missing:
    print(station_footfall[station_footfall["footfall"].isna()])
    raise RuntimeError(f"{n_missing} missing footfall rows -- stopping rather than leaving gaps.")

# Row count, primary key, and date-range checks -- Figure 3 plots exactly
# 101 candidates-and-context stations x 8 years (2019-2026); a wrong row
# count or a mislabelled year wouldn't necessarily show up as a NaN above.
n_stations = stations["naptan_id"].nunique()
expected_rows = n_stations * 8
assert len(station_footfall) == expected_rows, (
    f"Stopping: expected {n_stations} stations x 8 years = {expected_rows} rows, "
    f"got {len(station_footfall)}."
)
assert not station_footfall.duplicated(["naptan_id", "year"]).any(), (
    "Stopping: duplicate (naptan_id, year) rows in station_footfall."
)
assert sorted(station_footfall["year"].unique().tolist()) == list(range(2019, 2027)), (
    f"Stopping: expected years 2019-2026, got {sorted(station_footfall['year'].unique().tolist())}."
)
print(f"CHECK OK: {len(station_footfall)} rows ({n_stations} stations x 8 years), "
      f"no duplicate (naptan_id, year) keys, years run 2019-2026 with no gap.")

# %%
# --- Cross-check: our computed 2024 total (in millions) vs. the Zenodo ----
# --- dataset's independent single-year estimate, for a handful of --------
# --- stations -- a sense-check on the aggregation, not proof of either ----
# A fixed date here would break on any day other than when this script was
# first written -- scripts/03 names the file by the day it was fetched, not
# a fixed date, so this must glob for whichever copy is actually on disk,
# same as scripts/05 does for the borough boundaries.
zenodo_files = sorted(RAW_DIR.glob("zenodo_london_underground_metadata_*.csv"))
assert zenodo_files, (
    "Stopping: no zenodo_london_underground_metadata_*.csv in data/raw -- "
    "run scripts/03_fetch_zenodo_dataset.py first."
)
zenodo = pd.read_csv(zenodo_files[-1])
zenodo_2024 = zenodo.dropna(subset=["annual_usage_millions_2024"]).drop_duplicates("station_name")

check = station_footfall[station_footfall["year"] == 2024].merge(
    stations[["name", "footfall_name"]], on="name"
).merge(
    zenodo_2024[["station_name", "annual_usage_millions_2024"]],
    left_on="footfall_name", right_on="station_name", how="inner",
)
check["our_millions"] = check["footfall"] / 1_000_000
check["ratio"] = check["our_millions"] / check["annual_usage_millions_2024"]
print(check[["name", "our_millions", "annual_usage_millions_2024", "ratio"]].sample(
    min(8, len(check)), random_state=0
))
median_ratio = check["ratio"].median()
print(f"\nMedian ratio (our computed total / Zenodo estimate): {median_ratio:.2f}")
# This cross-check was previously done once by hand and only written up in
# SOURCES.md; asserting it here means it reruns, and re-verifies the
# aggregation, every time the footfall data is refetched, not just the one
# time it was checked.
assert 0.9 <= median_ratio <= 1.1, (
    f"Stopping: median ratio {median_ratio:.2f} is too far from 1.0 -- the "
    f"footfall aggregation and the Zenodo estimate should roughly agree."
)
print(f"CHECK OK: median ratio {median_ratio:.2f} is within [0.90, 1.10] of the "
      f"independent Zenodo estimate.")

# %%
out_path = PROC_DIR / "station_footfall_by_year.csv"
station_footfall.to_csv(out_path, index=False)
print(f"\nWrote {out_path}")
