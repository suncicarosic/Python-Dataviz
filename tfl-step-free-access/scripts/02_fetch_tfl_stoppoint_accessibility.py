# %%
# Fetch TfL's own live accessibility flag for every station on the Central
# and Piccadilly lines. This is the "Accessibility -> AccessViaLift" field
# from the StopPoint endpoint -- station-level, Yes/No, no platform/direction
# detail (that limitation is documented in data/SOURCES.md, not hidden).
#
# Endpoint: GET https://api.tfl.gov.uk/StopPoint/{id}
#
# We fetch one station at a time, not in a comma-separated batch. Tested
# interactively: a batch request (a) doesn't preserve request order, and
# (b) silently substitutes a combined "Hub" record (its own id, e.g.
# "HUBBDS" for Bond Street) for any major interchange station -- so there is
# no safe way to tell, from a batch response alone, which requested id a
# given record answers. Requesting one id at a time and keying the result by
# the id we actually asked for removes that ambiguity entirely.
import json
import time
from datetime import date
from pathlib import Path

import truststore

truststore.inject_into_ssl()
import requests

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
TODAY = date.today().isoformat()

# %%
# Collect the full set of station ids from the two outbound route-sequence
# files written by script 01 (outbound already contains every branch for
# both lines; we don't need inbound for this).
#
# Load the newest matching file rather than one stamped with today's date:
# script 01 names its output by the day IT ran, which is only today's date
# if 01 and 02 happen to run on the same calendar day. Globbing for the
# latest file lets 02 reuse 01's output on a later day without re-fetching.
station_ids = set()
for line in ["central", "piccadilly"]:
    matches = sorted(RAW_DIR.glob(f"tfl_route_sequence_{line}_outbound_*.json"))
    if not matches:
        raise FileNotFoundError(
            f"No tfl_route_sequence_{line}_outbound_*.json in data/raw -- "
            f"run scripts/01_fetch_tfl_route_sequence.py first."
        )
    path = matches[-1]
    payload = json.loads(path.read_text(encoding="utf-8"))
    for branch in payload.get("orderedLineRoutes", []):
        station_ids.update(branch.get("naptanIds", []))

station_ids = sorted(station_ids)
print(f"{len(station_ids)} unique station ids across both lines")

# %%
# Fetch one at a time; keep the requested id as the dict key so the join in
# script 04 is unambiguous regardless of what id TfL's response carries.
by_requested_id = {}
for i, station_id in enumerate(station_ids, start=1):
    url = f"https://api.tfl.gov.uk/StopPoint/{station_id}"
    # Retry on failure modes seen interactively while building this script
    # against the unauthenticated (no app_key) endpoint:
    #   - occasionally the same URL/headers serve XML instead of JSON
    #   - HTTP 429 once the per-minute rate limit is hit
    #   - once, for Hammersmith, TfL returned HTTP 200 with parseable JSON
    #     that was the wrong shape (missing "commonName") -- script 04 needs
    #     that field for every station, so a record without it is treated as
    #     a failed fetch too, not silently written and left to break later.
    record = None
    last_error = None
    for attempt in range(1, 6):
        resp = requests.get(url, timeout=30, headers={"Accept": "application/json"})
        if resp.status_code == 429:
            last_error = f"HTTP 429 (rate limited)"
            time.sleep(15)
            continue
        if resp.status_code != 200 or not resp.text.strip().startswith("{"):
            last_error = f"HTTP {resp.status_code} -- {resp.text[:300]!r}"
            time.sleep(2)
            continue
        try:
            candidate = resp.json()
        except ValueError as exc:
            last_error = f"could not parse JSON: {exc} -- body: {resp.text[:300]!r}"
            time.sleep(2)
            continue
        if "commonName" not in candidate:
            last_error = f"response has no 'commonName' field -- got keys: {sorted(candidate.keys())}"
            time.sleep(2)
            continue
        record = candidate
        break
    if record is None:
        raise RuntimeError(
            f"StopPoint request failed for {station_id} after {attempt} attempts: {last_error}"
        )
    by_requested_id[station_id] = record
    time.sleep(0.6)  # be polite to an unauthenticated, rate-limited endpoint
    if i % 20 == 0 or i == len(station_ids):
        print(f"fetched {i}/{len(station_ids)}")

# %%
out_path = RAW_DIR / f"tfl_stoppoint_accessibility_{TODAY}.json"
out_path.write_text(json.dumps(by_requested_id, indent=2), encoding="utf-8")
print(f"Wrote {len(by_requested_id)} station records -> {out_path}")

# %%
# Quick sanity read-back: how many came back as a combined "Hub" record
# (substituted id, e.g. HUBBDS for Bond Street) rather than echoing the
# requested station id. These are legitimate, correctly-keyed records --
# just worth seeing, since it's the quirk that drove the one-at-a-time design.
hub_substitutions = {
    req_id: rec.get("id")
    for req_id, rec in by_requested_id.items()
    if rec.get("id") != req_id
}
print(f"{len(hub_substitutions)} station(s) came back as a combined hub record:")
for req_id, hub_id in sorted(hub_substitutions.items()):
    print(f"  {req_id} -> {hub_id} ({by_requested_id[req_id].get('commonName')})")
