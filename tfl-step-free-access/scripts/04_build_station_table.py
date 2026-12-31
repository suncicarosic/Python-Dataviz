# %%
# Merge the three raw sources (TfL route sequence, TfL StopPoint
# accessibility, Zenodo step-free compilation) into the processed tables
# Figure 1 draws from. Every join and every classification decision prints a
# check so problems are visible, not silently swallowed -- see the "Checks"
# section at the bottom of the printed output for the final summary.
import json
import math
import re
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
PROC_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
PROC_DIR.mkdir(parents=True, exist_ok=True)

# %%
# --- 1. Branch order, from TfL Route/Sequence ------------------------------
# One row per (line, branch, position). This is just the ordered naptan-id
# list per branch -- unaffected by the hub-station quirk below, since it
# only concerns the *lookup table* for names/coordinates, not the sequence.
branch_rows = []
line_station_ids = {}  # line -> set of naptan_id

for line in ["central", "piccadilly"]:
    # Load the newest matching file rather than one stamped with today's
    # date: script 01 names its output by the day IT ran, not today, so a
    # fixed-date path here would break as soon as 01 and 04 run on different
    # days (see the same fix in scripts/02 and scripts/09).
    matches = sorted(RAW_DIR.glob(f"tfl_route_sequence_{line}_outbound_*.json"))
    if not matches:
        raise FileNotFoundError(
            f"No tfl_route_sequence_{line}_outbound_*.json in data/raw -- "
            f"run scripts/01_fetch_tfl_route_sequence.py first."
        )
    payload = json.loads(matches[-1].read_text(encoding="utf-8"))
    ids_this_line = set()
    for branch in payload.get("orderedLineRoutes", []):
        for seq_no, naptan_id in enumerate(branch["naptanIds"], start=1):
            branch_rows.append(
                {
                    "line": line,
                    "branch_name": branch["name"],
                    "seq_no": seq_no,
                    "naptan_id": naptan_id,
                }
            )
            ids_this_line.add(naptan_id)
    line_station_ids[line] = ids_this_line

branch_order = pd.DataFrame(branch_rows)
print(f"branch_order: {len(branch_order)} rows, "
      f"{branch_order['naptan_id'].nunique()} unique stations referenced")

# Verify: no duplicate (line, branch, position) triple, and within each
# branch the sequence is contiguous 1..n with no gap or repeat -- every map
# figure's line-drawing code assumes this ordering is clean, not just plausible.
assert not branch_order.duplicated(["line", "branch_name", "seq_no"]).any(), (
    "Stopping: duplicate (line, branch_name, seq_no) rows in branch_order."
)
for (line, branch_name), grp in branch_order.groupby(["line", "branch_name"]):
    expected = list(range(1, len(grp) + 1))
    actual = sorted(grp["seq_no"].tolist())
    assert actual == expected, (
        f"Stopping: {line}/{branch_name} has a gap or repeat in seq_no "
        f"(expected 1..{len(grp)}, got {actual})."
    )
print("CHECK OK: branch_order has no duplicate (line, branch_name, seq_no) rows, "
      "and every branch's seq_no is contiguous.")

# %%
# --- 2. TfL StopPoint accessibility flag, name and coordinates -------------
# Also the source of name/lat/lon for every station (not the Route/Sequence
# "stations" lookup array): checked interactively, that array keys each of
# the same 16 interchange stations (Bond Street, Bank, King's Cross, ...) by
# a combined "Hub" id with NO "stationId" field at all, so a lookup by the
# original naptan id silently fails for exactly those stations. The
# per-station StopPoint fetch in script 02 was deliberately keyed by the
# naptan id we requested, so it has no such gap.
# Load the newest matching file, not one stamped with today's date -- the
# same same-day coupling as above, since script 02 also names its output by
# the day it ran.
accessibility_matches = sorted(RAW_DIR.glob("tfl_stoppoint_accessibility_*.json"))
if not accessibility_matches:
    raise FileNotFoundError(
        "No tfl_stoppoint_accessibility_*.json in data/raw -- "
        "run scripts/02_fetch_tfl_stoppoint_accessibility.py first."
    )
by_requested_id = json.loads(accessibility_matches[-1].read_text(encoding="utf-8"))

station_rows = []
api_rows = []
for naptan_id, record in by_requested_id.items():
    lines_here = "+".join(
        sorted(line for line, ids in line_station_ids.items() if naptan_id in ids)
    )
    station_rows.append(
        {
            "naptan_id": naptan_id,
            "name": record["commonName"],
            "lat": record["lat"],
            "lon": record["lon"],
            "lines": lines_here,
        }
    )
    props = record.get("additionalProperties", [])
    access_props = {p["key"]: p["value"] for p in props if p["category"] == "Accessibility"}
    access_via_lift = access_props.get("AccessViaLift")  # "Yes" / "No" / None if absent
    api_rows.append(
        {
            "naptan_id": naptan_id,
            "api_response_id": record.get("id"),
            "api_is_hub_substitution": record.get("id") != naptan_id,
            "api_access_via_lift": access_via_lift,
        }
    )

stations = pd.DataFrame(station_rows)
api_df = pd.DataFrame(api_rows)
print(f"stations: {len(stations)} unique physical stations (name/lat/lon from StopPoint)")

n_no_accessibility_data = api_df["api_access_via_lift"].isna().sum()
print(f"TfL StopPoint accessibility: {len(api_df)} stations fetched, "
      f"{n_no_accessibility_data} have no Accessibility category at all "
      f"(all are hub substitutions: "
      f"{api_df.loc[api_df['api_access_via_lift'].isna(), 'api_is_hub_substitution'].all()})")

# %%
# --- 3. Zenodo step-free compilation ---------------------------------------
# Load the newest matching file, not one stamped with today's date -- the
# same same-day coupling fixed above, since script 03 also names its output
# by the day it ran.
zenodo_matches = sorted(RAW_DIR.glob("zenodo_london_underground_metadata_*.csv"))
if not zenodo_matches:
    raise FileNotFoundError(
        "No zenodo_london_underground_metadata_*.csv in data/raw -- "
        "run scripts/03_fetch_zenodo_dataset.py first."
    )
zenodo = pd.read_csv(zenodo_matches[-1])
print(f"\nZenodo dataset: {len(zenodo)} rows "
      f"(may include >1 row per station name, per its own README)")
n_blank_step_free = zenodo["step_free_dec2025"].isna().sum()
if n_blank_step_free:
    print(f"WARNING: {n_blank_step_free} Zenodo row(s) have a blank step_free_dec2025 value")


def normalise_name(name: str) -> str:
    """Fold a station name to a join key: lowercase, drop the TfL
    '... Underground Station' suffix, drop punctuation, collapse spaces."""
    name = name.lower()
    name = name.replace("underground station", "")
    name = name.replace("&", "and")
    name = re.sub(r"[^\w\s]", "", name)  # drop apostrophes, commas, periods, parens
    name = re.sub(r"\s+", " ", name).strip()
    return name


stations["name_key"] = stations["name"].map(normalise_name)
zenodo["name_key"] = zenodo["station_name"].map(normalise_name)

# A handful of TfL/Zenodo name pairs don't fold to the same key even after
# normalising (checked by hand against each one's lat/lon, not guessed):
#   - TfL "Heathrow Airport Terminal 4/5" vs Zenodo "Heathrow Terminal 4/5"
#   - TfL "King's Cross & St Pancras International" vs Zenodo "King's Cross
#     St Pancras" (whose own lines_served column also omits Piccadilly and
#     Victoria for this station -- a Zenodo data-quality quirk worth noting
#     in data/SOURCES.md, since we only use its step_free_dec2025 value here)
NAME_KEY_OVERRIDES = {
    "940GZZLUHR4": "heathrow terminal 4",
    "940GZZLUHR5": "heathrow terminal 5",
    "940GZZLUKSX": "kings cross st pancras",
}
stations["name_key"] = stations.apply(
    lambda r: NAME_KEY_OVERRIDES.get(r["naptan_id"], r["name_key"]), axis=1
)

# %%
# --- 4. Join Zenodo onto the station master by normalised name, with a ----
#        lat/lon distance check so a bad name-match doesn't pass silently.
def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


DISTANCE_FLAG_M = 300  # beyond this, treat the name match as unconfirmed

zenodo_rows = []
for _, st in stations.iterrows():
    matches = zenodo[zenodo["name_key"] == st["name_key"]]
    if matches.empty:
        zenodo_rows.append(
            {"naptan_id": st["naptan_id"], "zenodo_matched": False,
             "zenodo_step_free": None, "zenodo_match_distance_m": None,
             "zenodo_n_rows_matched": 0}
        )
        continue
    distances = matches.apply(
        lambda r: haversine_m(st["lat"], st["lon"], r["latitude"], r["longitude"]), axis=1
    )
    best_distance = distances.min()
    # "step-free somewhere at this physical station" = any matched row says TRUE
    any_step_free = bool(matches["step_free_dec2025"].fillna(False).any())
    zenodo_rows.append(
        {
            "naptan_id": st["naptan_id"],
            "zenodo_matched": True,
            "zenodo_step_free": any_step_free,
            "zenodo_match_distance_m": round(float(best_distance), 1),
            "zenodo_n_rows_matched": len(matches),
        }
    )
zenodo_join = pd.DataFrame(zenodo_rows)

unmatched = zenodo_join[~zenodo_join["zenodo_matched"]].merge(stations, on="naptan_id")
print(f"\nName join: {zenodo_join['zenodo_matched'].sum()}/{len(zenodo_join)} "
      f"stations matched to a Zenodo row")
if len(unmatched):
    print("UNMATCHED (no Zenodo row by name) -- needs manual check:")
    for _, r in unmatched.iterrows():
        print(f"  {r['naptan_id']}  {r['name']}")

far_matches = zenodo_join[
    zenodo_join["zenodo_matched"] & (zenodo_join["zenodo_match_distance_m"] > DISTANCE_FLAG_M)
]
if len(far_matches):
    print(f"SUSPICIOUS (matched by name but >{DISTANCE_FLAG_M}m away) -- needs manual check:")
    for _, r in far_matches.merge(stations, on="naptan_id").iterrows():
        print(f"  {r['naptan_id']}  {r['name']}  ({r['zenodo_match_distance_m']} m away)")

multi_row = zenodo_join[zenodo_join["zenodo_n_rows_matched"] > 1]
if len(multi_row):
    print(f"{len(multi_row)} station(s) matched >1 Zenodo row (resolved via OR on step_free):")
    for _, r in multi_row.merge(stations, on="naptan_id").iterrows():
        print(f"  {r['naptan_id']}  {r['name']}  ({r['zenodo_n_rows_matched']} rows)")

# %%
# --- 5. Resolve a single tier per station ----------------------------------
merged = stations.merge(api_df, on="naptan_id", how="left").merge(
    zenodo_join, on="naptan_id", how="left"
)


def resolve(row):
    has_api = pd.notna(row["api_access_via_lift"])
    has_zen = bool(row["zenodo_matched"]) and pd.notna(row["zenodo_step_free"])
    api_tier = (row["api_access_via_lift"] == "Yes") if has_api else None
    zen_tier = bool(row["zenodo_step_free"]) if has_zen else None

    if has_api and has_zen:
        if api_tier == zen_tier:
            return pd.Series([api_tier, "agree", "none"])
        # Real conflict between two independent sources -- the one case
        # that must be hand-checked before a station is used as a candidate.
        return pd.Series([zen_tier, "disagreement", "high"])
    if has_zen and not has_api:
        # TfL's own AccessViaLift field turned out to be populated for only
        # ~26 of our 101 stations with no obvious pattern (not just the 16
        # "hub" interchanges) -- checked interactively, not assumed. For
        # these, Zenodo is the only source; nothing to disagree with, so
        # this is routine, not alarming.
        return pd.Series([zen_tier, "zenodo_only_api_unavailable", "low"])
    if has_api and not has_zen:
        # API says something but no Zenodo row matched by name -- the
        # weaker single-source case, since Zenodo is our primary current
        # source; worth a look before relying on it for a candidate station.
        return pd.Series([api_tier, "api_only_zenodo_unmatched", "medium"])
    return pd.Series([None, "no_data", "blocking"])


merged[["step_free", "resolution", "severity"]] = merged.apply(resolve, axis=1)
merged["needs_manual_check"] = merged["severity"] != "none"
merged["resolved_tier"] = merged["step_free"].map(
    {True: "Step-free", False: "Not step-free"}
).fillna("Unknown")

n_unknown = (merged["resolved_tier"] == "Unknown").sum()
if n_unknown:
    raise RuntimeError(
        f"{n_unknown} station(s) have no usable step-free source at all -- "
        f"cannot plot Figure 1 until these are resolved by hand: "
        f"{merged.loc[merged['resolved_tier'] == 'Unknown', 'name'].tolist()}"
    )

# %%
# --- 5b. Manual verification of the 9 "disagreement" stations --------------
# Checked by hand on 2026-12-27 against TfL's official, current Step-free
# Tube Guide (content.tfl.gov.uk/step-free-tube-guide-map.pdf, December 2026
# edition -- found via the "Step free tube guide (PDF)" link on an individual
# TfL station page; the lrad-v2.xml feed linked from the API docs is still
# gated). For each station: either the Station Index entry's own wording, or
# the station name's colour on the map itself (bold = included as step-free;
# light grey = the map's own convention for "not possible"), plus the green
# boarding-ramp (R) / mini-ramp (M) symbol where present. This REPLACES the
# Zenodo-default fallback for exactly these 9 naptan ids -- nothing else.
MANUAL_VERIFICATION_DATE = "2026-12-27"
MANUAL_OVERRIDES = {
    # naptan_id: (verified_step_free, source note)
    "940GZZLUBSC": (False, "Station Index: 'Step-free interchange only' -- the guide's own "
                            "legend says a station is highlighted for street-to-platform access "
                            "OR step-free interchange; 'only' means just the latter holds here."),
    "940GZZLUCAR": (False, "Station name shown in light grey on the map -- the guide's own "
                           "convention for 'not possible'."),
    "940GZZLUHLT": (True, "Bold station name + green 'R' (boarding ramp) symbol on the map."),
    "940GZZLUHGD": (True, "Bold station name + green 'R' (boarding ramp) symbol on the map."),
    "940GZZLUHWT": (True, "Bold station name + green 'M' (mini ramp) symbol on the map."),
    "940GZZLUOAK": (True, "Bold station name + green 'M' (mini ramp) symbol on the map."),
    "940GZZLUSKS": (True, "Listed plainly in the Station Index (interchange note only, no "
                          "'only'/negative caveat)."),
    "940GZZLUUXB": (True, "Bold station name + green 'R' (boarding ramp) symbol on the map."),
    "940GZZLUWOF": (True, "Bold station name + green 'R' (boarding ramp) symbol on the map."),
}

n_overridden = 0
for naptan_id, (verified_step_free, note) in MANUAL_OVERRIDES.items():
    mask = merged["naptan_id"] == naptan_id
    if not mask.any():
        raise RuntimeError(f"Manual override naptan_id {naptan_id} not found in merged table")
    before = merged.loc[mask, "resolved_tier"].iloc[0]
    merged.loc[mask, "step_free"] = verified_step_free
    merged.loc[mask, "resolved_tier"] = "Step-free" if verified_step_free else "Not step-free"
    merged.loc[mask, "resolution"] = f"manually_verified_{MANUAL_VERIFICATION_DATE}"
    merged.loc[mask, "severity"] = "none"
    merged.loc[mask, "needs_manual_check"] = False
    after = merged.loc[mask, "resolved_tier"].iloc[0]
    changed = " (CHANGED)" if before != after else " (confirmed, no change)"
    n_overridden += 1
    print(f"Manual override: {merged.loc[mask, 'name'].iloc[0]:38s} "
          f"{before} -> {after}{changed} -- {note}")
print(f"{n_overridden} station(s) manually verified against TfL's live map.")

# %%
# --- 6. Write processed tables ----------------------------------------------
branch_order.to_csv(PROC_DIR / "branch_order.csv", index=False)

step_free_status = merged[
    [
        "naptan_id", "name", "lat", "lon", "lines",
        "api_access_via_lift", "api_is_hub_substitution",
        "zenodo_matched", "zenodo_step_free", "zenodo_match_distance_m",
        "resolved_tier", "resolution", "severity", "needs_manual_check",
    ]
].sort_values("name")
step_free_status.to_csv(PROC_DIR / "step_free_status.csv", index=False)

manual_check_list = step_free_status[step_free_status["needs_manual_check"]].sort_values(
    "severity", key=lambda s: s.map({"high": 0, "medium": 1, "low": 2})
)
manual_check_list.to_csv(PROC_DIR / "manual_check_list.csv", index=False)

# Verify, before trusting these files downstream: the row count matches the
# known total (101 unique Central+Piccadilly stations, Holborn counted once),
# naptan_id is a clean primary key, and every station actually got classified
# -- a silently-unresolved station would otherwise just vanish from Figure 2
# onward (its resolved_tier would read as NaN, not "Not step-free").
assert len(step_free_status) == 101, (
    f"Stopping: expected 101 unique stations, got {len(step_free_status)}."
)
assert step_free_status["naptan_id"].is_unique, "Stopping: duplicate naptan_id in step_free_status."
assert step_free_status["resolved_tier"].notna().all(), (
    "Stopping: a station has no resolved_tier -- every station must be classified "
    "Step-free or Not step-free."
)
print(f"CHECK OK: {len(step_free_status)} unique stations, naptan_id is a clean key, "
      f"every station has a resolved_tier.")

print(f"\nWrote {PROC_DIR / 'branch_order.csv'}")
print(f"Wrote {PROC_DIR / 'step_free_status.csv'}")
print(f"Wrote {PROC_DIR / 'manual_check_list.csv'} "
      f"({len(manual_check_list)} stations flagged)")

# %%
# --- 7. Final summary checks -------------------------------------------------
print("\n=== CHECKS ===")
for line in ["central", "piccadilly"]:
    ids_on_line = set(branch_order.loc[branch_order["line"] == line, "naptan_id"])
    line_status = step_free_status[step_free_status["naptan_id"].isin(ids_on_line)]
    n_gap = (line_status["resolved_tier"] == "Not step-free").sum()
    print(f"{line.capitalize():10s}: {len(ids_on_line)} unique stations, "
          f"{n_gap} not step-free, {len(ids_on_line) - n_gap} step-free")

print(f"\nResolution breakdown:\n{step_free_status['resolution'].value_counts().to_string()}")
print(f"\n{(manual_check_list['severity'] == 'high').sum()} station(s) with a genuine "
      f"source DISAGREEMENT -- must hand-check against TfL's map before use as a candidate:")
for _, r in manual_check_list[manual_check_list["severity"] == "high"].iterrows():
    print(f"  {r['name']:35s} ({r['resolution']})")
print(f"\n{(manual_check_list['severity'] == 'medium').sum()} station(s) single-sourced "
      f"from the API only (Zenodo name unmatched) -- worth a look if used as a candidate:")
for _, r in manual_check_list[manual_check_list["severity"] == "medium"].iterrows():
    print(f"  {r['name']:35s} ({r['resolution']})")
print(f"\n{(manual_check_list['severity'] == 'low').sum()} station(s) single-sourced from "
      f"Zenodo only (TfL's AccessViaLift field not populated) -- routine, listed for the record.")
