# %%
# Extract each LSOA's centroid (code, name, latitude, longitude) for Figure
# 2's catchment analysis -- a station "reaches" an LSOA if that LSOA's
# centroid falls within its 800m catchment radius.
#
# Source: ONS's official "Lower layer Super Output Areas (December 2021)
# Boundaries EW" dataset (the BFE/V10/RUC variant), covering all of England
# & Wales. ONS's own live ArcGIS services for this dataset (both the
# boundaries and the separate population-weighted-centroid product) refused
# every attempt to query them programmatically ("Token Required", HTTP 499),
# including from other public ArcGIS Online users who had re-shared the same
# item -- so this was downloaded by hand from its public, unauthenticated
# distribution page on data.gov.uk/ONS Open Geography Portal and placed at
# data/raw/ons_lsoa_boundaries_2021_ew/ (the dataset's full polygon file
# (.shp) is ~500MB and not needed -- this reads only its attribute table
# (.dbf), which already carries a ready-made LAT/LONG column per LSOA).
#
# IMPORTANT CAVEAT (kept from the original plan): these LAT/LONG values are
# each LSOA's GEOMETRIC centroid, as computed by ONS's own GIS software --
# not the official ONS population-weighted centroid (that specific product
# is the one that was token-gated). For an area the size of an LSOA this is
# a minor approximation, but it is not the most accurate option available in
# principle, only the most accurate one actually reachable here.
#
# No new fetch code is needed -- this parses the .dbf file directly using
# Python's own struct module (the dBASE format is simple and fully
# documented), avoiding a new shapefile-parsing dependency.
import struct
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
PROC_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
PROC_DIR.mkdir(parents=True, exist_ok=True)

DBF_PATH = RAW_DIR / "ons_lsoa_boundaries_2021_ew" / "LSOA_2021_EW_BFE_V10_RUC.dbf"

# %%
# --- Parse the dBASE (.dbf) header: record count, record length, and the ---
# --- field layout (name, type, byte-length), so we know exactly where ------
# --- each column's bytes sit inside every fixed-length record. -------------
with open(DBF_PATH, "rb") as f:
    header = f.read(32)
    n_records = struct.unpack("<i", header[4:8])[0]
    header_len = struct.unpack("<h", header[8:10])[0]
    record_len = struct.unpack("<h", header[10:12])[0]
    print(f"Header says: {n_records} records, header_len={header_len}, record_len={record_len}")

    f.seek(32)
    fields = []
    while True:
        fd = f.read(32)
        if fd[0:1] == b"\r":  # field-descriptor terminator
            break
        name = fd[0:11].split(b"\x00")[0].decode("latin1")
        flen = fd[16]
        fields.append((name, flen))
    print(f"Fields: {[name for name, _ in fields]}")

    # Byte offset of each field within a record (+1 skips the leading
    # deletion-flag byte every dBASE record starts with).
    offsets = {}
    pos = 1
    for name, flen in fields:
        offsets[name] = (pos, flen)
        pos += flen

    def read_field(record_bytes: bytes, field_name: str) -> str:
        o, l = offsets[field_name]
        return record_bytes[o : o + l].decode("latin1").strip()

    # header_len (from the file's own header, not our read position) is
    # where actual record data starts -- trusting the loop's end position
    # instead overshoots by the terminator-detecting read.
    rows = []
    for i in range(n_records):
        f.seek(header_len + i * record_len)
        rec = f.read(record_len)
        rows.append(
            {
                "lsoa_code": read_field(rec, "LSOA21CD"),
                "lsoa_name": read_field(rec, "LSOA21NM"),
                "lat": float(read_field(rec, "LAT")),
                "lon": float(read_field(rec, "LONG")),
            }
        )

lsoa_centroids = pd.DataFrame(rows)
print(f"\nParsed {len(lsoa_centroids)} LSOA centroid rows.")
print(lsoa_centroids.head())

# %%
# --- Checks: expected row count, duplicates, missing/blank codes, and a ----
# --- bounding-box sanity check for England & Wales --------------------------
n_dupes = lsoa_centroids["lsoa_code"].duplicated().sum()
n_blank = (lsoa_centroids["lsoa_code"] == "").sum()

print(f"Row count: {len(lsoa_centroids)} (expected {n_records})")
print(f"Duplicate LSOA codes: {n_dupes}")
print(f"Blank LSOA codes: {n_blank}")
print(
    f"Lat range: {lsoa_centroids['lat'].min():.3f} - {lsoa_centroids['lat'].max():.3f} "
    f"(England & Wales: ~49.9-55.8)"
)
print(
    f"Lon range: {lsoa_centroids['lon'].min():.3f} - {lsoa_centroids['lon'].max():.3f} "
    f"(England & Wales: ~-5.8-1.8)"
)

if len(lsoa_centroids) != n_records:
    raise RuntimeError(
        f"Parsed {len(lsoa_centroids)} rows but the file header says "
        f"{n_records} -- stopping rather than using an incomplete parse."
    )
if n_dupes:
    raise RuntimeError(f"{n_dupes} duplicate LSOA code(s) -- stopping.")
if n_blank:
    raise RuntimeError(f"{n_blank} blank LSOA code(s) -- stopping, parser offsets may be wrong.")
if not (49.0 <= lsoa_centroids["lat"].min() and lsoa_centroids["lat"].max() <= 56.0):
    raise RuntimeError("Latitude values fall outside England & Wales -- stopping.")
if not (-6.5 <= lsoa_centroids["lon"].min() and lsoa_centroids["lon"].max() <= 2.0):
    # -6.5 (not -6.0) because the Isles of Scilly -- part of England, included
    # in this dataset -- sit at about 49.95N, -6.3W, further west than the
    # English/Welsh mainland.
    raise RuntimeError("Longitude values fall outside England & Wales -- stopping.")

# %%
out_path = PROC_DIR / "lsoa_centroids_2021.csv"
lsoa_centroids.to_csv(out_path, index=False)
print(f"\nWrote {out_path}")
