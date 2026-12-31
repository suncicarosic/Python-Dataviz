# Step-free access on the Central and Piccadilly lines

## Audience, decision, and question

- **Audience:** A TfL committee that can fund step-free access feasibility studies at **three**
  stations on the Central and Piccadilly lines.
- **Decision or discussion:** Which three not-step-free stations the committee should fund.
- **Central question:** Of the stations on these two lines that are not step-free, which three
  would give the most residents new step-free access, without funding two stations that would
  mostly serve the same people?

## Executive summary

Of 101 stations on the Central and Piccadilly lines, 65 are not step-free (35 of 49 on Central,
31 of 53 on Piccadilly). Ranking the 65 by how many residents an upgrade would newly reach within
an 800m catchment, the top candidates are Holloway Road, Mile End, Caledonian Road, Arsenal and
Finsbury Park. The raw top three (Holloway Road, Mile End, Caledonian Road) would not be the best
use of three separate studies: Holloway Road and Caledonian Road's catchments share a small real
overlap. Swapping Caledonian Road for the fifth-ranked Finsbury Park (a 4.3% smaller new-access
total) buys a clean result: two independent calculations (population-weighted street-network
catchments, and geometric catchment-domain overlap) both confirm **Holloway Road, Mile End and
Finsbury Park** reach entirely distinct residents, no pair sharing any catchment population.
Together they would give an estimated 90,989 residents new step-free access, and all three remain
busy stations whose footfall is still below 2019 levels (Holloway Road -34.6%, Mile End -29.0%,
Finsbury Park -2.0%, through 19 December 2026). **Recommendation: fund feasibility studies at
Holloway Road, Mile End and Finsbury Park.**

## Project structure

```text
tfl-step-free-access/
├── README.md                    # this file
├── story.md                     # stakeholder-facing narrative (the 5 figures, in order)
├── ai-disclosure.md
├── contribution-statement.md
├── scripts/                     # fetch + build steps, run as plain .py files ("# %%" cells)
├── notebooks/                   # Figures 2-5, each a self-contained notebook
├── data/
│   ├── README.md                # this folder's provenance, grain, dictionary, checks
│   ├── SOURCES.md                # full per-dataset research notes, licences, caveats
│   ├── raw/                      # fetched (or, where noted below, manually downloaded) inputs
│   └── processed/                # cleaned tables each figure reads
└── figures/                      # final fig1-fig5, PNG + PDF
```

## Reproduce the analysis

Clone the course repository and check out this project's branch:

```bash
git clone https://github.com/suncicarosic/Python-Dataviz.git
cd Python-Dataviz
git checkout add-tfl-step-free-access-project
```

From the course-repository root (`Python-Dataviz/`), synchronise the locked environment:

```bash
uv sync --locked
```

Then, still from the repository root, run the fetch/build scripts and notebooks **in this exact
order**. Every step writes into `tfl-step-free-access/data/raw/` or `data/processed/`, so each
later step can assume the earlier ones already ran.

```bash
# Figure 1 -- step-free gaps
uv run python tfl-step-free-access/scripts/01_fetch_tfl_route_sequence.py
uv run python tfl-step-free-access/scripts/02_fetch_tfl_stoppoint_accessibility.py
uv run python tfl-step-free-access/scripts/03_fetch_zenodo_dataset.py
uv run python tfl-step-free-access/scripts/04_build_station_table.py
uv run python tfl-step-free-access/scripts/06_fetch_london_boroughs.py
uv run python tfl-step-free-access/scripts/05_figure1_step_free_gaps.py

# Figure 2 -- where an upgrade reaches the most new residents
uv run python tfl-step-free-access/scripts/07_fetch_lsoa_population.py
```

**One manual download is required here** (see `data/README.md` for why): ONS's LSOA boundary
service refuses every programmatic request, so download *"Lower layer Super Output Areas
(December 2021) Boundaries EW (BFE) (V10) and Rural Urban Classification"* from
<https://www.data.gov.uk/dataset/ba4a64d2-e25e-4a05-aa04-db94cb3912b5/lower-layer-super-output-areas-december-2021-boundaries-ew-bfe-v10-and-rural-urban-classificati2>
(public, no login), extract the archive, and place its files at
`tfl-step-free-access/data/raw/ons_lsoa_boundaries_2021_ew/`. Script 08 reads only one file from
that folder, by this exact name: `LSOA_2021_EW_BFE_V10_RUC.dbf` (it parses the attribute table
directly; the ~500MB `.shp` polygon file in the same archive is not needed and can be left out or
deleted). Then continue:

```bash
uv run python tfl-step-free-access/scripts/08_fetch_lsoa_boundaries.py
uv run jupyter execute --inplace tfl-step-free-access/notebooks/figure2_new_access.ipynb

# Figure 3 -- how busy are the candidates, and how has that changed
uv run python tfl-step-free-access/scripts/09_fetch_station_footfall.py
uv run jupyter execute --inplace tfl-step-free-access/notebooks/figure3_busyness_trend.ipynb

# Figure 4 -- would any two candidates serve the same people
uv run python tfl-step-free-access/scripts/10_fetch_street_isochrones.py
uv run jupyter execute --inplace tfl-step-free-access/notebooks/figure4_network_isochrones.ipynb
uv run jupyter execute --inplace tfl-step-free-access/notebooks/figure4_paper_style_overlap.ipynb

# Figure 5 -- which three stations should the committee fund
uv run jupyter execute --inplace tfl-step-free-access/notebooks/figure5_recommendation.ipynb
```

Each notebook can equally be opened in VS Code and run top to bottom ("Restart and Run All") with
the `dataviz-course (3.12.x)` kernel — the one `uv sync` creates at the repository root.

`notebooks/figure4_network_isochrones.ipynb` is not one of the five final figures (the chosen
Figure 4 is the paper-style domain/overlay map), but it must still be run: it is the one place
`data/processed/catchment_overlap_network_vs_circle.csv` gets written, and Figure 5 reads that
file directly. 

## Data source and limitations

Three TfL sources (Unified API route sequence and accessibility flags, and the Network Demand
footfall data), one third-party compilation (a Zenodo dataset of step-free status), three UK
government geography/population sources (GLA borough boundaries, ONS/nomis Census 2021
population, ONS LSOA boundaries), and OpenStreetMap street data (via `osmnx`). Full provenance,
licences, and a per-dataset data dictionary are in [`data/README.md`](data/README.md); the
complete research trail — every caveat, cross-check, and manual override found while building
this — is in [`data/SOURCES.md`](data/SOURCES.md).

The most important limitations carried into the figures:

- **Station-level, not platform/direction-level**, step-free status for most of the 101 stations
  (TfL's own finer-grained distinction isn't available in any bulk source found); the 9 stations
  where TfL's API and the Zenodo dataset disagreed were individually checked against TfL's current
  published Step-free Tube Guide.
- **Straight-line, not routed walking, 800m catchments** in Figure 2's ranking (no road-network
  routing was in scope for that figure). Figure 4's overlap check uses the real street-network
  walking catchment instead, specifically to confirm the ranking's simplification doesn't change
  which stations would double-count residents.
- **Geometric, not population-weighted, LSOA centroids** (the official population-weighted
  product was not programmatically reachable; the geometric centroid is a minor approximation at
  LSOA scale, not the most accurate option in principle).
- **2026 footfall is year-to-date** (through 19 December), not a complete year.
- **Re-running `scripts/09_fetch_station_footfall.py` on a later date is not guaranteed to
  reproduce the exact footfall numbers quoted in this README and `story.md`** — a re-download was
  observed to return different values than the ones this project's figures and text are built on.
  At minimum, 2026's year-to-date cutoff keeps moving forward as the year continues; whether TfL
  also revises already-published figures on this source was not separately confirmed. The committed
  tables in `data/processed/` and every number in the text reflect the data as originally fetched;
  they are not regenerated to match a later re-fetch, and a later re-fetch should not be used to
  "correct" them.

## Verification summary

- Zenodo download's checksum matched the md5 published on its Zenodo record.
- nomis Census 2021 population: 35,672 LSOA rows, no missing values, no duplicate codes; grand
  total 59,597,601 matches the published England & Wales Census 2021 total.
- ONS LSOA boundary file: correct shapefile signature and record count (35,672, matching the
  population file and the known national LSOA count); spot-checked records against known
  locations; no duplicate or blank LSOA codes; lat/lon bounding box sane for England & Wales.
- Station footfall aggregation cross-checked against the Zenodo dataset's independent
  `Annual_Usage_Millions_2024` figure for all 101 stations: median ratio 0.99.
- Figure 4's re-derived per-station catchment totals were checked against Figure 2's own saved
  totals for all 8 shortlisted candidates: exact match, 0 mismatches.
- The 9 stations where TfL's API and the Zenodo dataset disagreed on step-free status were each
  checked by hand against TfL's current, publicly published Step-free Tube Guide PDF; 4 of the 9
  flipped the value Figure 1 had previously shown.
- The final three stations' `resolved_tier` was asserted to be "Not step-free" before Figure 5 was
  drawn (a wrong recommendation here would be a serious error, not just a display bug).
- Every pairwise overlap among the final three stations was confirmed zero by two independent
  methods (population-weighted street-network catchments, and geometric catchment-domain overlap).
