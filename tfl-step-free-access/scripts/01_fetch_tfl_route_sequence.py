# %%
# Fetch the ordered list of stations on every branch of the Central and
# Piccadilly lines from TfL's Unified API, and save the raw response exactly
# as returned. This is the backbone for "which stations exist, in what order,
# on which branch" -- everything downstream (step-free join, the figure's
# station positions) is built from these files, not from memory or a guess.
#
# Endpoint: GET https://api.tfl.gov.uk/Line/{line}/Route/Sequence/{direction}
# Docs: https://tfl.gov.uk/info-for/open-data-users/api-documentation
# Licence: TfL open data terms (attribution required -- see data/SOURCES.md).
# No API key needed at this call volume (tested interactively before writing
# this script).
import json
from datetime import date
from pathlib import Path

import truststore

truststore.inject_into_ssl()  # use the OS certificate store (needed on this machine's network)
import requests

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
TODAY = date.today().isoformat()

LINES = ["central", "piccadilly"]
DIRECTIONS = ["outbound", "inbound"]

# %%
# Fetch each line x direction combination. We stop hard on any non-200 --
# a silent fallback here would mean guessing at station order, which the
# brief and the user both explicitly forbid.
for line in LINES:
    for direction in DIRECTIONS:
        url = f"https://api.tfl.gov.uk/Line/{line}/Route/Sequence/{direction}"
        resp = requests.get(url, params={"excludeCrowding": "true"}, timeout=30)
        if resp.status_code != 200:
            raise RuntimeError(
                f"TfL Route/Sequence request failed for {line}/{direction}: "
                f"HTTP {resp.status_code} -- {resp.text[:300]}"
            )
        payload = resp.json()
        branches = payload.get("orderedLineRoutes", [])
        stations = payload.get("stations", [])
        out_path = RAW_DIR / f"tfl_route_sequence_{line}_{direction}_{TODAY}.json"
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(
            f"{line:10s} {direction:9s} -> {len(branches)} branch(es), "
            f"{len(stations)} station records -> {out_path.name}"
        )

# %%
print("Done. Raw route-sequence files written to", RAW_DIR)
