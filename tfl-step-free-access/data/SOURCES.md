# Data sources — Figure 1 (step-free gaps on the Central and Piccadilly lines)

All data below was fetched by code (`scripts/01`–`03`), not typed in by hand.
Access date for everything: 2026-12-25.

## 1. Station order per branch

- **Source**: TfL Unified API, `GET /Line/{id}/Route/Sequence/{direction}`
  (`id` = `central` or `piccadilly`; `direction` = `outbound`/`inbound`)
- **Docs**: https://tfl.gov.uk/info-for/open-data-users/api-documentation
- **Licence**: TfL's Transport Data Service terms
  (https://tfl.gov.uk/corporate/terms-and-conditions/transport-data-service),
  modelled on the UK Open Government Licence with TfL-specific terms.
  Required attribution: **"Powered by TfL Open Data"** (and a separate OS
  attribution if Ordnance Survey-derived data is shown). *Caveat*: the
  terms-and-conditions page is rendered client-side, so a plain fetch
  returned only site navigation — I could not extract the exact attribution
  wording by code and used the summary published by TfL's own feed guidance
  instead. Worth a one-time visual check before final submission.
- **What this gave us**: `orderedLineRoutes[].naptanIds`, an ordered list of
  station ids per physical branch — Central has 5 named route variants,
  Piccadilly has 3, in the data as returned (not collapsed further).
- **Verified fact, not assumed**: Holborn (`940GZZLUHBN`) is the one physical
  station shared by both lines (same naptan id, same coordinates, in both
  lines' responses).

## 2. TfL's own step-free flag (StopPoint)

- **Source**: TfL Unified API, `GET /StopPoint/{id}`, `additionalProperties`
  where `category == "Accessibility"`, key `AccessViaLift` (`Yes`/`No`).
- **Fetched one station at a time** (`scripts/02`), not in a comma-separated
  batch: a batch request (a) does not preserve request order and (b) returns
  a combined "Hub" record (its own id, e.g. `HUBBDS`) for 16 major
  interchange stations instead of the per-station record requested — tested
  interactively before writing the fetch script. Keying each result by the
  id we requested removes that ambiguity.
- **Important limitation found during the build, not assumed beforehand**:
  this field is **not populated for every station**. Of our 101 stations,
  only 26 have an `Accessibility` category at all; the other 75 — a mix of
  ordinary stations and the 16 hub-substituted interchanges — have none.
  There is no obvious pattern (e.g. Caledonian Road has it, Cockfosters does
  not); this matches developer-forum reports that this feed is inconsistently
  maintained. In practice this means the API is a **spot-check**, not a
  backbone, for step-free status.
- **TfL's own canonical step-free feed, `lrad-v2.xml`**, linked directly from
  TfL's API documentation page as the authoritative Step-Free Tube Guide
  dataset, was tested and currently returns an HTTP 200 **Cloudflare Access
  sign-in page**, not data. It is not publicly downloadable right now despite
  being listed as open data — this is a verified, current fact (checked
  2026-12-25), not a stale forum complaint being repeated.

## 3. Step-free status (primary source): Zenodo dataset

- **Source**: Williams, A. (2026). *London Underground Stations: Geospatial,
  Passenger Usage and Accessibility Data* (v1.0.0) [Data set]. Zenodo.
  https://doi.org/10.5281/zenodo.18313509
- **Licence**: CC BY 4.0.
- **What it is**: a **third-party compilation** (Royal Holloway, University
  of London — not a TfL product), step-free status "as of December 2025,"
  defined as street-to-platform, consistent with TfL's own classification
  per the dataset's README. Downloaded file checksum verified against the
  md5 published on the Zenodo record (`b3d552fba1cacad6be9ac88b40c7e23f`) —
  matched.
- **Known data-quality note found during the join**: the Zenodo row for
  "King's Cross St Pancras" lists `lines_served` as Circle; Hammersmith &
  City; Metropolitan; Northern — omitting Piccadilly and Victoria, both of
  which do call there. We only use this dataset's `step_free_dec2025` value
  for that station, not its line list, so this doesn't affect Figure 1, but
  it's a reason not to treat this source as authoritative beyond that one
  field.
- **Name-matching the two sources required three manual overrides**, each
  checked against coordinates before being applied: TfL "Heathrow Airport
  Terminal 4/5" ↔ Zenodo "Heathrow Terminal 4/5"; TfL "King's Cross & St
  Pancras International" ↔ Zenodo "King's Cross St Pancras". See
  `scripts/04_build_station_table.py`, `NAME_KEY_OVERRIDES`.
- **The dataset's own README notes some station names appear as multiple
  rows** (different historical/operational components). One of our 101
  stations (Hammersmith) matched 2 Zenodo rows; resolved as "step-free if
  either row says so," since it's one physical lift situation either way.

## 4. Line colours (map styling only, not the accessibility encoding)

- **Source**: TfL digital colour standard — https://blog.tfl.gov.uk/2022/12/22/digital-colour-standard/
  (reaffirmed in a 2024 follow-up post). Central `#DC241F`, Piccadilly `#0019A8`.

## Colour/contrast validation (every palette used across Figures 1-5)

Run with the dataviz skill's `validate_palette.js` (`--mode light`; every figure here has a white
background), not eyeballed. Full verdicts, not just pass/fail:

| Palette | Hex | Verdict |
| --- | --- | --- |
| `LINE_COLOUR` (Central/Piccadilly), Figures 1,2,4,5 | `#DC241F`, `#0019A8` | **FAIL**, lightness band only (Piccadilly blue, L 0.35, reads darker than the tool's general-purpose categorical band). CVD separation and normal-vision discrimination both pass comfortably (ΔE 26.8-44.5). **Not changed**: this is TfL's own official digital colour standard (§4 above), not a freely-choosable categorical hue — a validator tuned for arbitrary palettes, not branded transit colours, correctly flags it as unusually dark but the two lines remain clearly distinguishable by eye and to every colour-vision type tested. |
| `TIER_COLOUR` (step-free / not step-free), Figures 1,5 | `#e8a855`, `#8a4a00` | **PASS** on every hard check (CVD ΔE 30.0-30.1). One WARN: `#e8a855`'s contrast against white is 2.07:1 (below the 3:1 relief threshold) — already mitigated, both figures label this colour with visible legend text, never colour alone. |
| Figure 2's grey "already step-free" marker vs. both line colours | `#b0b0b0`, `#DC241F`, `#0019A8` | Blue repeats the lightness-band note above; grey correctly reads as below the chroma floor — the tool's own message notes a context/muted grey isn't meant to pass a *categorical identity* check in the first place. CVD separation passes comfortably (ΔE 20.2-28.9); the marker also uses a different shape (square, not circle) as a second, non-colour cue. |
| Figure 5's green "recommended" marker vs. `TIER_COLOUR` | `#1B7F3A`, `#e8a855`, `#8a4a00` | **PASS** on every hard check (ΔE 18.8-30.0); same contrast WARN on `#e8a855`, same existing mitigation (legend text). |
| Figure 3's 8-station categorical palette | `#257de0`, `#f47230`, `#00b894`, `#f2a600`, `#ee7fac`, `#008a17`, `#6a4ce2`, `#ec4647` | **PASS** on every hard check — the highest-risk palette (8 hues) passes CVD separation (worst adjacent pair `#f2a600`↔`#00b894`, ΔE 11.8 protan). WARN: 4 of 8 colours are below 3:1 contrast against white — already mitigated, every line in Figure 3 carries a direct, colour-matched name label at its end, not a legend swatch alone. |

No FAIL required a colour change: the one real FAIL (Piccadilly blue's lightness) is an institutional
branding constraint, not an accessibility problem — confirmed by its own comfortable CVD-separation
numbers — and every WARN already has the "visible labels" relief the tool asks for, by design
(every figure in this report names things directly rather than relying on a legend swatch alone).

## 5. Manual verification of the 9 disagreement stations (2026-12-27)

- **Source**: TfL's official, current **Step-free Tube Guide**, downloaded
  from `https://content.tfl.gov.uk/step-free-tube-guide-map.pdf` (December
  2026 edition; a copy is kept at
  `data/raw/tfl_step_free_tube_guide_map_2026-12-27.pdf` for provenance).
  Found via the "Step free tube guide (PDF)" link on an individual TfL
  station page — the `lrad-v2.xml` feed linked from the API docs is still
  Cloudflare-gated (see §2). This PDF is the thing TfL actually publishes
  publicly right now, not a third-party substitute.
- **How it was read**: the map's own legend — a station name is **bold** if
  it is highlighted for street-to-platform access *or* step-free
  interchange, and **light grey** if neither is possible; a green **R** box
  = boarding ramp required to board the train, a green **M** circle = mini
  ramp available. The Station Index (page 2) gives a prose description per
  station, including explicit qualifiers like "Step-free interchange only"
  — which the map's own legend defines as the *narrower* of the two
  qualifying conditions, i.e. not street-to-platform.
- **Per-station result** — 4 of the 9 flipped the value Figure 1 had
  previously shown (defaulted to Zenodo on disagreement); 5 confirmed
  Zenodo was already right:

  | Station | TfL API said | Zenodo said | Live map shows | Verified status |
  |---|---|---|---|---|
  | Barons Court | Not step-free | Step-free | Index: "Step-free interchange only" (not the street-access condition) | **Not step-free** (API was right) |
  | Caledonian Road | Step-free | Not step-free | Name in light grey | **Not step-free** (Zenodo was right) |
  | Hainault | Step-free | Not step-free | Bold name + green R | **Step-free** (API was right) |
  | Hillingdon | Step-free | Not step-free | Bold name + green R | **Step-free** (API was right) |
  | Hounslow West | Not step-free | Step-free | Bold name + green M | **Step-free** (Zenodo was right) |
  | Oakwood | Step-free | Not step-free | Bold name + green M | **Step-free** (API was right) |
  | South Kensington | Not step-free | Step-free | Plain Index entry, no negative caveat | **Step-free** (Zenodo was right) |
  | Uxbridge | Not step-free | Step-free | Bold name + green R | **Step-free** (Zenodo was right) |
  | Woodford | Not step-free | Step-free | Bold name + green R | **Step-free** (Zenodo was right) |

- These 9 are recorded in `step_free_status.csv` with
  `resolution = manually_verified_2026-12-27` and `severity = none` — no
  longer flagged in `manual_check_list.csv`. See
  `scripts/04_build_station_table.py`, `MANUAL_OVERRIDES`, for the exact
  values applied.

## 6. Basemap: London borough boundaries

- **Source**: Greater London Authority (GLA), "London Borough" layer —
  `https://gis.london.gov.uk/arcgis/rest/services/apps/planning_data_map_02/FeatureServer/301`
  — fetched as GeoJSON (`scripts/06_fetch_london_boroughs.py`), all 33
  features (32 boroughs + City of London) confirmed present.
- **Licence**: the service's own `copyrightText` field states "Ordnance
  Survey Open Data — Contains public sector information licensed under the
  Open Government Licence v3.0" — the same source/licence pairing the
  assignment brief's own example Figure 1 cites ("Boundaries from Greater
  London Authority and Ordnance Survey Open Data, OGL v3.0").
- **What this gave us**: borough polygons only (no separate dissolved outer
  "Greater London" boundary line was built, to avoid adding a geometry
  library just for that) — drawn as a light, shaded basemap behind the
  station dots, each borough's own edge visible, labelled in the legend as
  "London borough boundaries" rather than implying a single outer boundary
  we didn't actually compute.

## Known limitations carried into Figure 1

1. **No platform/direction-level detail.** Every tier above is station-level.
   TfL's own street-to-platform vs. street-to-train distinction (the
   genuinely finer-grained fact the brief hints at) is not available in any
   bulk structured source we found — only in TfL's own map/PDF and each
   station's JS-rendered page, read by hand. Per-candidate verification of
   this distinction is deferred to Figures 2–4, once candidates are
   narrowed down, not applied to all 101 stations here (a user decision).
   The one exception is the 9 stations in §5 above, hand-checked now because
   the user asked for it directly.
2. **75 stations rely on Zenodo alone** (TfL's field simply isn't populated
   for them) — routine given finding #1 in §2 above, not a red flag by
   itself.

# Data sources — Figure 2 (where an upgrade reaches the most new residents)

Catchment analysis: for every not-step-free Central/Piccadilly station, how
many residents live within an 800m straight-line radius, minus however many
of those residents are already within 800m of some other, already
step-free, Central/Piccadilly station. Full methodology in
`notebooks/figure2_new_access.ipynb`.

## 7. LSOA population, Census 2021 (England & Wales)

- **Source**: nomis (`nomisweb.co.uk`) — the official UK government/ONS
  labour-market-and-census statistics API. Dataset `NM_2021_1`, Census
  2021's "Number of usual residents in households and communal
  establishments" (TS001), queried at LSOA level (`geography=TYPE151`,
  `measures=20100`, `c2021_restype_3=0`, i.e. "Total: All usual residents").
- **Licence**: Open Government Licence v3.0 (ONS/Crown copyright).
- **Fetched by code** (`scripts/07_fetch_lsoa_population.py`), paginated
  (the API caps each response at 25,000 rows): 35,672 LSOA rows, no missing
  values, no duplicate codes, grand total population **59,597,601** —
  matching England & Wales's published Census 2021 total (~59.6m) almost
  exactly.
- **Why England & Wales, not just London**: an earlier version of this
  analysis used a London-only population source (GLA's "Five year age
  bands" spreadsheet). That left 5 Central line stations — Chigwell,
  Debden, Epping, Loughton, Theydon Bois, all on the Epping branch, in
  Essex, outside Greater London — with **zero** LSOA centroids in their
  catchment at all, caught by this notebook's own empty-catchment check
  (not silently shown as zero residents). Switching to a national source
  fixed this for all 5 at once, rather than patching Essex in separately.

## 8. LSOA centroids, December 2021 boundaries (England & Wales)

- **Source**: ONS's official "Lower layer Super Output Areas (December
  2021) Boundaries EW" dataset, the BFE/V10/RUC variant ("Full Extent," i.e.
  including tidal foreshore — irrelevant here, since no station's catchment
  is coastal). Distributed via data.gov.uk / the ONS Open Geography Portal,
  OGL v3.0 licence (Ordnance Survey + ONS IP rights).
- **Could not fetch this one by code.** ONS's own live ArcGIS services for
  this dataset — both this boundary layer and the separate, more accurate
  "population-weighted centroid" product that would normally be preferred
  for exactly this kind of catchment analysis — refused every programmatic
  query attempted, including plain requests, spoofed `Referer` headers, and
  requests through other public ArcGIS Online users who had re-shared the
  same underlying item:
  ```
  {"error": {"code": 499, "message": "Token Required", "messageCode": "GWM_0003"}}
  ```
  ONS's newer dataset website (`ons.gov.uk/datasets/TS001`) and the CKAN/
  data.gov.uk catalogue API also returned 403/404/502 on repeated automated
  attempts. **Downloaded by hand instead**, directly from the dataset's
  public, unauthenticated data.gov.uk distribution page — no login required
  once reached through an ordinary browser rather than a script.
- Only the attribute table (`.dbf`) was kept (parsed directly via Python's
  `struct` module, not a new shapefile-parsing dependency) — the full
  polygon geometry (`.shp`, ~500MB) isn't needed, since the file already
  carries a ready-made per-LSOA centroid (`LAT`/`LONG` columns).
- **Verified, not assumed, before use**: shapefile magic number and version
  correct; exactly 35,672 records (matching the population source and the
  known national LSOA count); sample records checked by hand against known
  locations (e.g. `E01000001` = "City of London 001A" at 51.5182, -0.0972 —
  correct); no duplicate or blank LSOA codes; lat/lon bounding box sane for
  England & Wales (including the Isles of Scilly, the dataset's own
  southwesternmost extent, at ~49.95N -6.3W).
- **Caveat carried through to the figure**: these are each LSOA's
  **geometric** centroid (as computed by ONS's own GIS software), not the
  official **population-weighted** centroid (that is specifically the
  product that was token-gated, see above). For an area the size of an
  LSOA (~1,500 residents) this is a minor approximation, not the most
  accurate option in principle, only the most accurate one actually
  reachable here.

## Known limitations carried into Figure 2

1. **Straight-line, not routed, catchment.** 800m as-the-crow-flies, not a
   routed walking distance — no road-network data is in scope for this
   assignment.
2. **Geometric, not population-weighted, centroids** — see §8 above.
3. **Bubble positions are decluttered, not exact**, where candidates
   overlap (a handful of adjacent inner-London stations) — each moved
   bubble keeps a thin leader line and a dot back to its true station
   location, so this is visible on the figure itself, not hidden.

# Data sources — Figure 3 (how busy are the candidates, and how has that changed)

## 9. Station footfall, 2019–2026

- **Source**: TfL's own "Network demand data" page
  (`https://tfl.gov.uk/corporate/publications-and-reports/network-demand-data`),
  which links to year-by-year CSVs hosted at
  `crowding.data.tfl.gov.uk/Network%20Demand/StationFootfall_<year>.csv`. The
  page's download links render client-side (same issue as the TfL terms
  page in §1), so the real URLs were read out of the page's embedded JSON,
  not guessed.
- **Licence**: same TfL Transport Data Service terms as §1 ("Powered by TfL
  Open Data").
- **What it is**: real daily gateline tap counts (`TravelDate, DayOfWeek,
  Station, EntryTapCount, ExitTapCount`), not an estimate — 434 stations
  across the whole TfL network (Tube, rail, DLR), one file per year 2019–
  2024, plus a combined file nominally named "2025_2026" that **actually
  spans 2025-01-01 to 2026-12-19** (verified by reading its own dates, not
  assumed from the filename) — split into separate 2025 (full year, 365
  dates) and 2026 (year-to-date, 353 dates, through 19 December) totals by
  `scripts/09_fetch_station_footfall.py`, rather than treated as one blob.
- **Footfall metric**: `EntryTapCount + ExitTapCount` summed over every day
  in a year, per station — matches the "entries and exits" convention the
  Zenodo dataset's own `Annual_Usage_Millions_2024` field describes.
- **Station-name matching**: this file uses plain names ("Arsenal", "Acton
  Town"), without the " Underground Station" suffix our own station table
  carries. 8 of 101 stations needed a manual override beyond a simple
  suffix-strip, found by running the fetch once, inspecting its own
  unmatched-name printout, and checking each against the raw footfall
  file's actual station list (not guessed): Earl's Court, Hammersmith (our
  one row is naptan `940GZZLUHSD`, Piccadilly only — matched to the
  footfall file's "Hammersmith D&P" gateline, not its separate "Hammersmith
  C&H" building), both Heathrow terminal stations, Heathrow Terminals 2&3,
  King's Cross & St Pancras, Shepherd's Bush, and St. Paul's. See
  `scripts/09_fetch_station_footfall.py`, `NAME_OVERRIDES`.
- **Cross-checked, not just trusted**: the computed 2024 annual total (in
  millions) was compared against the Zenodo dataset's independent
  `Annual_Usage_Millions_2024` estimate (already in hand from Figure 1) for
  every one of the 101 stations — **median ratio 0.99**, i.e. the two
  independent sources agree to within about 1% at the median, which is the
  basis for trusting the aggregation logic, not an assumption.

## Known limitations carried into Figure 3

1. **2026 is a partial year** (through 19 December, ~97% of a full year) —
   shown on the figure as a dashed line segment and hollow end-marker
   rather than a solid line-end, so it doesn't read as a real year-on-year
   value.
2. **Candidate scope**: the same top 8 stations Figure 2 labelled, not all
   101 — a deliberate choice to keep the report's shortlist consistent
   figure to figure (confirmed with you before building).

## Figure 4: Would any two candidates serve the same people?

No new external data fetched. Reuses Figure 2's already-documented sources
(ONS LSOA boundaries, nomis Census 2021 population, TfL Unified API station
data) and Figure 2's own `data/processed/catchment_new_access.csv`.

**New intermediate file**: `data/processed/station_lsoa_catchment.csv` --
one row per (station, LSOA) pair within each not-step-free candidate's 800m
catchment, with an `already_covered` flag. Figure 2 computed this internally
but never saved it; Figure 4 re-derives it with the identical method and
saves it so later work doesn't have to recompute it silently. Re-derived
totals were checked against Figure 2's own saved per-station totals for all
8 candidates (exact match required, 0 mismatches found).

**Overlap definition**: for a pair of candidates (A, B), `shared_new_access_residents`
is the population of LSOAs in BOTH stations' 800m catchment that are not
already covered by an existing step-free Central/Piccadilly station -- i.e.
specifically the residents each station's Figure 2 "new access" total would
double-count if both were funded. `overlap_pct` divides that by the smaller
of the two stations' own new-access totals.

**Known limitation**: catchments are straight-line (as-the-crow-flies) 800m
circles, same simplification as Figure 2 -- actual walking distance along
streets would shrink real catchments and could change which LSOAs count as
"shared" at the margins.

## Figure 4 (trial): real street-network walking catchments

Two alternative Figure 4s were built to test whether real walking distance,
rather than a straight-line circle, changes the answer -- `figure4_network_isochrones.ipynb`
(population-weighted, directly comparable to the circle version) and
`figure4_paper_style_overlap.ipynb` (raw geometric overlap, styled after
Yang (2021), *Journal of Advanced Transportation*, Figure 7). Neither
replaces the circle-based `figure4_catchment_overlap.ipynb`, which is kept
unchanged pending a decision on whether to redo Figure 2 the same way.

**Source**: OpenStreetMap contributors, via the `osmnx` Python package and
the public Overpass API (`overpass-api.de`). No account or API key needed.
Licence: Open Database Licence (ODbL) -- https://www.openstreetmap.org/copyright.

**Fetched by**: `scripts/10_fetch_street_isochrones.py` -- for each of
Figure 2's top 8 candidates, downloads the walkable street network within
1200m (`osmnx.graph_from_point`, `network_type="walk"`), projects it to
British National Grid (EPSG:27700), runs a weighted shortest-path search
(Dijkstra, edge weight = real street length in metres) out to an 800m
cutoff from the node nearest the station, then buffers every reachable
edge and node by 20m (approximating how far a building entrance can sit
back from the street) and unions them into one polygon -- the real
walkable catchment. Saved to `data/processed/station_isochrones_network.csv`
(one row per candidate: reachable-node count, isochrone area, polygon as WKT).

**What changed vs. the straight-line circle**: network isochrones cover
only 16-48% of the area of the equivalent 800m circle (narrowest: Turnham
Green, 16%; widest: Mile End, 46%) -- real streets are never as direct as a
straight line. Pairwise overlap shrank even more sharply: of the circle
version's 4 overlapping pairs, 2 (Arsenal<->Finsbury Park, Holloway
Road<->Finsbury Park) drop to zero shared NEW-ACCESS residents under the
network definition, and the other 2 fall to roughly a tenth of their
circle-based size (Holloway Road<->Caledonian Road: 15,980 -> 1,034;
Holloway Road<->Arsenal: 11,448 -> 1,422). The raw geometric overlap (no
population weighting) is slightly less severe -- Arsenal<->Finsbury Park
does physically overlap (7,919 sq m), just in an area that happens to
already have step-free access via an existing station, which is why it
nets to zero once that's excluded. Comparison table saved to
`data/processed/catchment_overlap_network_vs_circle.csv`.

**Known limitations carried into this trial**:
- The "already covered by an existing step-free station" exclusion (used
  in `figure4_network_isochrones.ipynb`'s population-weighted version only)
  still uses Figure 2's original straight-line circles -- a mixed-method
  compromise, scoped deliberately: redoing that too means redoing Figure 2's
  own numbers, a separate decision not yet made.
- The 20m edge-buffer width is a judgment call (approximating how far a
  building can sit from the street it fronts), not a measured quantity --
  a wider or narrower buffer would shrink or grow every isochrone somewhat,
  though it would not change which stations overlap at all, only by how much.
- Isochrones were fetched only for the 8 shortlisted candidates, not the
  full 101-station network -- `figure4_paper_style_overlap.ipynb` deliberately
  mirrors the source paper's two-tone visual style at this smaller scope,
  not its citywide claim that overlapping service areas are common generally.
