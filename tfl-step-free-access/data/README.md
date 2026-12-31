# Project data

Full per-dataset research notes — exact endpoints, every caveat and manual override found while
building this, and the live-map verification of the 9 stations where sources disagreed — are in
[`SOURCES.md`](SOURCES.md). This file gives the submission-facing summary the brief asks for:
provenance, grain, a data dictionary for the key processed files, and the checks performed.

## Source and permission

| Dataset | Creator / publisher | Source | Licence | Accessed | Redistributable? |
| --- | --- | --- | --- | --- | --- |
| Line route sequence; StopPoint accessibility flag | Transport for London | TfL Unified API, `/Line/{id}/Route/Sequence`, `/StopPoint/{id}` | TfL Transport Data Service terms (OGL-style; attribution "Powered by TfL Open Data") | 2026-12-25 / 2026-12-27 | Yes, with attribution |
| Station footfall 2019-2026 | Transport for London | `crowding.data.tfl.gov.uk`, Network Demand data | Same TfL terms as above | 2026-12-28 | Yes, with attribution |
| London Underground Stations: Geospatial, Passenger Usage and Accessibility Data (step-free status) | Williams, A. (2026) | Zenodo, DOI [10.5281/zenodo.18313509](https://doi.org/10.5281/zenodo.18313509) | CC BY 4.0 | 2026-12-25 / 2026-12-27 | Yes, with attribution |
| London Borough boundaries | Greater London Authority / Ordnance Survey | `gis.london.gov.uk` ArcGIS FeatureServer | OGL v3.0 (OS Open Data) | 2026-12-27 | Yes, with attribution |
| Census 2021 usual-resident population by LSOA (`NM_2021_1`) | ONS, via nomis | `nomisweb.co.uk` API | OGL v3.0 (Crown copyright) | 2026-12-28 | Yes, with attribution |
| Lower layer Super Output Areas (Dec 2021) Boundaries EW, BFE V10 | ONS | [data.gov.uk dataset page](https://www.data.gov.uk/dataset/ba4a64d2-e25e-4a05-aa04-db94cb3912b5/lower-layer-super-output-areas-december-2021-boundaries-ew-bfe-v10-and-rural-urban-classificati2) — **manually downloaded**, ONS's live query service refused every programmatic request (see `SOURCES.md §8`) | OGL v3.0 + OS/ONS IP rights | 2026-12-28 | Derived centroid CSV: yes, with attribution. Raw file itself is not in this repo (large, and `data/raw/` is git-ignored) — re-download it yourself at the link above to re-run `scripts/08`. |
| OpenStreetMap street network (walking isochrones) | OpenStreetMap contributors, via `osmnx`/Overpass API | `overpass-api.de` | ODbL | 2026-12-29 | Yes, share-alike: any redistributed extract must stay open and credit "© OpenStreetMap contributors" |

No confidential, personal, or restricted data is used anywhere in this project — every source
above is public open data, and the population/footfall figures are area- or station-level
aggregates, not individual records.

## Coverage and grain

- **Stations analysed**: all 101 stations on the Central (49) and Piccadilly (53) lines combined
  (Holborn, served by both, counted once), as returned by TfL's own route-sequence endpoint —
  `step_free_status.csv`, one row per station.
- **Branch order**: `branch_order.csv`, one row per (line, named branch, sequence position) —
  290 rows, preserving TfL's own branch structure (Central has 5 route variants, Piccadilly 3) in
  the order stations are actually visited.
- **Catchment ranking**: `catchment_new_access.csv`, one row per **not-step-free** candidate
  station (65 rows) — the 36 already-step-free stations aren't ranked, since the question is only
  which upgrade would help.
- **Population**: `lsoa_population_2021.csv` / `lsoa_centroids_2021.csv`, one row per Lower-layer
  Super Output Area in **England & Wales** (35,672 rows each) — national, not London-only, scope
  was needed because 5 Central line stations (Chigwell, Debden, Epping, Loughton, Theydon Bois)
  sit in Essex, outside Greater London.
- **Footfall**: `station_footfall_by_year.csv`, one row per (station, year), 2019 through 2026 —
  101 stations × 8 years = 808 rows. 2026 is year-to-date (through 19 December), not a full year.
- **Network isochrones / overlap**: `station_isochrones_network.csv`, one row per shortlisted
  candidate (8 rows — the top 8 by new-access, not all 65). `catchment_overlap_network_vs_circle.csv`,
  one row per candidate **pair** with any overlap under the straight-line method (4 rows out of 28
  possible pairs among the top 8).
- **Manual-check list**: `manual_check_list.csv`, the 75 stations (of 101) where TfL's own
  `AccessViaLift` field is simply absent, carried forward as a visible worklist rather than
  silently treated as "not step-free."

## Data dictionary

**`step_free_status.csv`** (grain: one row per station) — backs Figure 1 and every later figure's
station list.

| Field | Meaning | Unit / coding | Missing-value meaning |
| --- | --- | --- | --- |
| `naptan_id` | TfL's station identifier | string, e.g. `940GZZLUHBN` | never missing (join key) |
| `name` | Station name | string | — |
| `lines` | Line(s) serving this station | `central`, `piccadilly`, or both | — |
| `api_access_via_lift` | TfL's own live step-free flag | `Yes` / `No` / blank | blank = TfL has no `Accessibility` record for this station (75 of 101) |
| `zenodo_step_free` | Zenodo dataset's step-free flag, Dec 2025 | boolean | — |
| `resolved_tier` | The value actually used downstream | `Step-free` / `Not step-free` | never missing |
| `resolution` | How `resolved_tier` was decided | `agreement`, `zenodo_default`, `manually_verified_2026-12-27` | — |
| `needs_manual_check` | Flagged for the 75-station worklist | boolean | — |

**`catchment_new_access.csv`** (grain: one row per not-step-free candidate) — backs Figure 2 and
the ranking used in Figures 3-5.

| Field | Meaning | Unit / coding | Missing-value meaning |
| --- | --- | --- | --- |
| `residents_in_catchment` | Residents within 800m straight-line radius | count | — |
| `residents_already_covered` | Of those, residents already within 800m of a different step-free Central/Piccadilly station | count | — |
| `residents_new_access` | `residents_in_catchment - residents_already_covered` — the figure actually ranked and charted | count | — |
| `n_lsoas_in_catchment` | How many LSOAs contribute to the count | count | 0 would mean an empty catchment (checked for; none found after switching to the national population source) |

**`station_footfall_by_year.csv`** (grain: one row per station-year) — backs Figure 3.

| Field | Meaning | Unit / coding | Missing-value meaning |
| --- | --- | --- | --- |
| `year` | Calendar year | 2019-2026 | 2026 is partial (through 19 Dec) |
| `footfall` | `EntryTapCount + ExitTapCount`, summed over every day in the year | count (gateline taps) | — |

**`catchment_overlap_network_vs_circle.csv`** (grain: one row per overlapping pair) — backs
Figure 4's and Figure 5's zero-overlap claim.

| Field | Meaning | Unit / coding | Missing-value meaning |
| --- | --- | --- | --- |
| `pair` | The two candidate stations | `"A <-> B"` | — |
| `shared_residents_circle` | Shared new-access residents under the straight-line 800m method | count | — |
| `shared_residents_network` | Same, under the real street-network walking catchment | count | 0 = confirmed no real overlap |
| `network_as_pct_of_circle` | How much the network estimate shrank vs. the circle estimate | ratio | — |

## Transformations and checks

- **Joining TfL, Zenodo and footfall records** required matching on station *name*, since naptan
  IDs aren't shared across sources: 3 manual name overrides to join TfL ↔ Zenodo, 8 to join against
  the footfall file (full list in `scripts/04_build_station_table.py` and
  `scripts/09_fetch_station_footfall.py`; reasons in `SOURCES.md §3` and `§9`).
- **Duplicate rows**: the Zenodo dataset lists Hammersmith as two rows (different historical
  components); resolved as "step-free if either row says so." No duplicate LSOA codes found in
  either the population or boundary source (checked explicitly, not assumed).
- **Row-count checks**: `lsoa_population_2021.csv` and `lsoa_centroids_2021.csv` both hold exactly
  35,672 rows — the known national LSOA count, and matching each other.
- **Value checks against an independent source**: nomis's population grand total (59,597,601)
  matches the published England & Wales Census 2021 total; the computed 2024 footfall total, per
  station, has a median ratio of 0.99 against the Zenodo dataset's own independent usage estimate.
- **Checksum**: the Zenodo download's md5 matched the checksum published on its Zenodo record.
- **Re-derivation check**: Figure 4 independently re-derives each candidate's catchment population
  and checks it against Figure 2's own saved total for all 8 shortlisted candidates — exact match,
  0 mismatches.
- **The 9 stations where TfL's API and Zenodo disagreed** were resolved by hand against TfL's
  current, publicly published Step-free Tube Guide PDF, not by defaulting to either source — see
  `SOURCES.md §5` for the full per-station table and reasoning.
- **Known, documented simplifications** (not treated as hidden assumptions): 800m catchments are
  straight-line, not routed walking distance, in Figure 2's ranking; LSOA centroids are geometric,
  not population-weighted (the official product was not programmatically reachable); Figure 4's
  street-network catchments use a 20m building-setback buffer, a judgement call, not a measured
  quantity.
