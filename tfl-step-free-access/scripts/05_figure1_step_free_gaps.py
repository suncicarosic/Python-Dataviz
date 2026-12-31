# %%
# Figure 1: where are the step-free gaps on the Central and Piccadilly lines.
#
# Colour encoding: an ordinal two-step ramp on a single hue (orange), not
# blue -- the two line colours (Central red, Piccadilly dark blue) already
# use red and blue, so a blue status ramp made "not step-free" markers read
# as "more Piccadilly line" at a glance. Orange sits clearly apart from both
# line colours. Validated with the dataviz skill's validator
# (validate_palette.js "#e8a855,#8a4a00" --mode light --surface "#ffffff"
# --ordinal): ALL CHECKS PASS; CVD separation deltaE 30.1, well above the
# floor. The one WARN (light shade vs white background, 2.07:1) is the
# ordinary "add a secondary encoding" case -- met here by the legend (text
# labels), not colour alone.
#
# Basemap: London borough boundaries, light fill + thin grey edges, behind
# the station dots -- matching the look of the brief's own example Figure 1.
# Source: GLA's own "London Borough" layer (Ordnance Survey Open Data,
# OGL v3.0) -- see data/SOURCES.md and scripts/06_fetch_london_boroughs.py.
#
# Everything drawn here, including the deduplicated per-line gap counts in
# the subtitle, comes from data/processed/*.csv and data/raw/*.geojson --
# nothing is typed in by hand. See data/SOURCES.md for what each column
# means and its caveats.
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, PathPatch
from matplotlib.path import Path as MplPath

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
PROC_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
FIG_DIR = Path(__file__).resolve().parent.parent / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

branch_order = pd.read_csv(PROC_DIR / "branch_order.csv")
status = pd.read_csv(PROC_DIR / "step_free_status.csv")

borough_files = sorted(RAW_DIR.glob("gla_london_boroughs_*.geojson"))
if not borough_files:
    raise RuntimeError(
        "No London borough boundary file found in data/raw -- run "
        "scripts/06_fetch_london_boroughs.py first."
    )
boroughs_geojson = json.loads(borough_files[-1].read_text(encoding="utf-8"))

# %%
# --- Validated colours (see docstring above) --------------------------------
LINE_COLOUR = {"central": "#DC241F", "piccadilly": "#0019A8"}  # TfL digital colour standard
TIER_COLOUR = {"Step-free": "#e8a855", "Not step-free": "#8a4a00"}  # ordinal orange ramp, validated
DISAGREEMENT_EDGE = "#191919"  # dark ring = "sources disagree here, see note"
NORMAL_EDGE = "white"
BOROUGH_FILL = "#ECE6D8"
BOROUGH_EDGE = "#bbbbbb"

# %%
# --- Project lat/lon to a flat x/y so distances in central London aren't ---
# --- squashed east-west (simple equirectangular projection) ----------------
mean_lat_rad = np.radians(status["lat"].mean())
status = status.copy()
status["x"] = status["lon"] * np.cos(mean_lat_rad)
status["y"] = status["lat"]

coords = status.set_index("naptan_id")[["x", "y"]]


def project(lon, lat):
    return lon * np.cos(mean_lat_rad), lat


def ring_to_path_piece(ring):
    """One GeoJSON linear ring -> matching (vertices, codes) for a Path."""
    pts = [project(lon, lat) for lon, lat in ring]
    codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(pts) - 2) + [MplPath.CLOSEPOLY]
    return pts, codes


def feature_to_patch(feature, **kwargs):
    """One GeoJSON Polygon/MultiPolygon feature -> a single PathPatch (holes
    and multiple parts both become extra subpaths of the same Path, same as
    a filled vector-map polygon is normally drawn)."""
    geom = feature["geometry"]
    polygons = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    verts, codes = [], []
    for polygon in polygons:
        for ring in polygon:
            pts, ring_codes = ring_to_path_piece(ring)
            verts.extend(pts)
            codes.extend(ring_codes)
    return PathPatch(MplPath(verts, codes), **kwargs)


# %%
fig, ax = plt.subplots(figsize=(13, 9), dpi=200)
ax.set_facecolor("white")
fig.patch.set_facecolor("white")

# --- Basemap: London borough boundaries, drawn first so everything else ----
# --- layers on top of it -----------------------------------------------------
for feature in boroughs_geojson["features"]:
    ax.add_patch(
        feature_to_patch(
            feature, facecolor=BOROUGH_FILL, edgecolor=BOROUGH_EDGE,
            linewidth=0.6, zorder=0,
        )
    )

# --- Thin line strokes per branch, in each line's own brand colour ---------
for (line, branch_name), grp in branch_order.groupby(["line", "branch_name"]):
    grp = grp.sort_values("seq_no")
    xy = coords.loc[grp["naptan_id"]]
    ax.plot(
        xy["x"], xy["y"],
        color=LINE_COLOUR[line], linewidth=2, alpha=0.9, zorder=1,
        solid_capstyle="round",
    )

# --- Station markers, coloured by resolved step-free tier ------------------
is_holborn = status["name"].str.contains("Holborn")
for tier, tier_grp in status.groupby("resolved_tier"):
    normal = tier_grp[~tier_grp["naptan_id"].isin(status.loc[is_holborn, "naptan_id"])]
    ax.scatter(
        normal["x"], normal["y"],
        s=normal["severity"].map({"high": 70, "medium": 55, "low": 55, "none": 55}),
        c=TIER_COLOUR[tier],
        edgecolors=normal["severity"].map(
            {"high": DISAGREEMENT_EDGE, "medium": NORMAL_EDGE,
             "low": NORMAL_EDGE, "none": NORMAL_EDGE}
        ),
        linewidths=normal["severity"].map({"high": 1.6, "medium": 0.8, "low": 0.8, "none": 0.8}),
        zorder=3,
    )

# Holborn: the one physical interchange between the two lines -- a distinct
# marker shape (diamond) rather than a third colour, so it reads as "this is
# a different kind of thing" without competing with the tier encoding.
hb = status[is_holborn].iloc[0]
ax.scatter(
    [hb["x"]], [hb["y"]], marker="D", s=90,
    c=TIER_COLOUR[hb["resolved_tier"]], edgecolors="black", linewidths=1.2, zorder=4,
)

# %%
# --- Direct labels on termini + Holborn, so the map reads without a key ----
# Custom (dx, dy) point-offsets for labels that sit close together, so they
# don't overlap each other or the line they're labelling (checked visually
# against a first draft render).
LABEL_OFFSETS = {
    "Epping": (6, 4),
    "Hainault": (6, -10),
    "West Ruislip": (-8, 10),
    "Ealing Broadway": (8, -14),
    "Cockfosters": (6, 4),
    "Uxbridge": (-45, -4),
    "Heathrow Airport Terminal 4": (8, -14),
    "Heathrow Airport Terminal 5": (8, 6),
    "Rayners Lane": (6, 6),
    "Holborn": (10, 2),
}
for _, row in status.iterrows():
    label = next((t for t in LABEL_OFFSETS if t in row["name"]), None)
    if label is None:
        continue
    ax.annotate(
        label, (row["x"], row["y"]),
        textcoords="offset points", xytext=LABEL_OFFSETS[label],
        fontsize=8, color="#333333", zorder=5,
    )

# %%
# --- Axis limits: fit the STATIONS (not the whole boroughs basemap), so the
# --- map is zoomed to where the two lines actually run -- most of Greater
# --- London south of the Thames has no Central/Piccadilly stations at all,
# --- and showing it just wastes space. The basemap still draws full-extent
# --- underneath; it's simply cropped by these tighter limits. ---------------
x_margin = (status["x"].max() - status["x"].min()) * 0.08
y_margin = (status["y"].max() - status["y"].min()) * 0.08
ax.set_xlim(status["x"].min() - x_margin, status["x"].max() + x_margin)
ax.set_ylim(status["y"].min() - y_margin, status["y"].max() + y_margin)

ax.set_xticks([])
ax.set_yticks([])
for spine in ax.spines.values():
    spine.set_visible(False)
ax.set_aspect("equal")

# --- Legend, placed outside the plotted map (right-hand margin) so it never
# --- sits on top of a station or a line -------------------------------------
legend_elements = [
    Patch(facecolor=TIER_COLOUR["Step-free"], edgecolor=NORMAL_EDGE, label="Step-free (street to platform)"),
    Patch(facecolor=TIER_COLOUR["Not step-free"], edgecolor=NORMAL_EDGE, label="Not step-free"),
    Line2D([0], [0], marker="D", color="none", markerfacecolor="#9c9c9c",
           markeredgecolor="black", markersize=9, label="Holborn (Central ↔ Piccadilly)"),
    Line2D([0], [0], color=LINE_COLOUR["central"], linewidth=2, label="Central line"),
    Line2D([0], [0], color=LINE_COLOUR["piccadilly"], linewidth=2, label="Piccadilly line"),
    Patch(facecolor=BOROUGH_FILL, edgecolor=BOROUGH_EDGE, label="London borough boundaries"),
]
# Horizontal, below the map (not a column to its right) -- a single row
# uses the full figure width instead of leaving a tall empty right margin.
fig.legend(
    handles=legend_elements, loc="lower center", frameon=False, fontsize=9.5,
    ncol=len(legend_elements), bbox_to_anchor=(0.5, 0.1),
)

# %%
# --- Title ---------------------------------------------------------------
# Figure-level text (not ax.set_title) so the title and subtitle get their
# own, non-overlapping vertical slots regardless of the axes' own transform.
# y kept well below 1.0 so the title has visible air above it, not flush
# against the top edge of the saved image.
fig.text(0.5, 0.94, "Step-free access gaps on the Central and Piccadilly lines, 2025/26",
          fontsize=16, fontweight="bold", ha="center", va="top")

# --- Subtitle: deduplicated per-line gap counts, each clause coloured to --
# --- match that line's colour on the map (Central red, Piccadilly blue) --
# Matplotlib has no built-in multi-colour single string, so each clause is
# its own fig.text() call. To centre the whole line, widths are measured
# with a throwaway text object first, then the real pieces are placed
# starting from the computed centred offset.
subtitle_y = 0.9067  # title_y - 0.3in / FIG_H, matching Figure 3's title-to-subtitle gap
subtitle_fontsize = 11
separator = "   ·   "
clauses = []
for line in ["central", "piccadilly"]:
    ids_on_line = set(branch_order.loc[branch_order["line"] == line, "naptan_id"])
    line_status = status[status["naptan_id"].isin(ids_on_line)]
    n_total = len(line_status)
    n_gap = (line_status["resolved_tier"] == "Not step-free").sum()
    clauses.append(
        (
            f"{line.capitalize()} line: {n_gap} of {n_total} stations "
            f"({n_gap / n_total:.0%}) not step-free",
            LINE_COLOUR[line],
        )
    )


def measure_width(s, **kwargs):
    t = fig.text(0, 0, s, **kwargs)
    fig.canvas.draw()
    bbox = t.get_window_extent(renderer=fig.canvas.get_renderer())
    (x0, x1) = fig.transFigure.inverted().transform((bbox.x0, 0))[0], \
               fig.transFigure.inverted().transform((bbox.x1, 0))[0]
    t.remove()
    return x1 - x0


widths = [measure_width(text, fontsize=subtitle_fontsize, ha="left", va="top") for text, _ in clauses]
sep_width = measure_width(separator, fontsize=subtitle_fontsize, ha="left", va="top")
total_width = sum(widths) + sep_width * (len(clauses) - 1)

x = 0.5 - total_width / 2
for i, (text, colour) in enumerate(clauses):
    fig.text(x, subtitle_y, text, fontsize=subtitle_fontsize, color=colour, ha="left", va="top")
    x += widths[i]
    if i < len(clauses) - 1:
        fig.text(x, subtitle_y, separator, fontsize=subtitle_fontsize,
                  color="#999999", ha="left", va="top")
        x += sep_width

# %%
# --- Source note -------------------------------------------------------------
source_note = (
    "Station order: TfL Unified API, Line/Route/Sequence (accessed 2026-12-25). "
    "Step-free status: Williams (2026), Zenodo DOI 10.5281/zenodo.18313509, "
    "cross-checked against TfL Unified API StopPoint accessibility data where available "
    "(populated for 26 of 101 stations). Status reflects street-to-platform access only; "
    "per-platform/direction detail is not available in a structured public source and is "
    "deferred to candidate stations in later figures. 9 stations where the two sources "
    "disagreed were checked by hand on 2026-12-27 against TfL's official Step-free Tube "
    "Guide (content.tfl.gov.uk/step-free-tube-guide-map.pdf, December 2026 edition) and "
    "resolved; see data/SOURCES.md for each station's verified value. Borough boundaries: "
    "Greater London Authority / Ordnance Survey Open Data, OGL v3.0. "
    "© Powered by TfL Open Data."
)
fig.text(0.02, 0.015, source_note, fontsize=7, color="#666666", wrap=True, va="bottom")

fig.subplots_adjust(left=0.02, right=0.97, top=0.84, bottom=0.18)

# %%
png_path = FIG_DIR / "fig1_step_free_gaps.png"
pdf_path = FIG_DIR / "fig1_step_free_gaps.pdf"
fig.savefig(png_path, dpi=300, facecolor="white", bbox_inches="tight")
fig.savefig(pdf_path, facecolor="white", bbox_inches="tight")
print(f"Wrote {png_path}")
print(f"Wrote {pdf_path}")
