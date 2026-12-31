# %% [markdown]
# # Fetch real street-network walking isochrones (800m) for Figure 2's top 8 candidates
#
# Source: OpenStreetMap, via the `osmnx` package + the Overpass API
# (overpass-api.de). Licence: OpenStreetMap contributors, Open Database
# Licence (ODbL) -- https://www.openstreetmap.org/copyright. No account or
# API key needed (unlike the Mapbox/OpenRouteService isochrone APIs).
#
# Method: for each candidate station, fetch the walkable street network
# within 1200m, project to British National Grid (EPSG:27700, real metres),
# find the network node nearest the station, then run a weighted
# shortest-path search (Dijkstra, edge weight = real street length in
# metres) out to an 800m cutoff. The reachable edges and nodes, each
# buffered by 20m (an approximation of how far a building entrance can sit
# back from the street centreline) and unioned together, form the real
# walkable catchment polygon -- as opposed to Figures 1-4's straight-line
# 800m circle.
#
# This is a trial for Figure 4 only, to compare against the circle-based
# version before deciding whether to redo Figures 2 and 4 with this method.

# %%
import truststore
truststore.inject_into_ssl()  # this machine sits behind a corporate TLS proxy; use the OS cert store

from pathlib import Path

import networkx as nx
import osmnx as ox
import pandas as pd
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

PROJECT_DIR = Path(__file__).resolve().parent.parent
PROC_DIR = PROJECT_DIR / "data" / "processed"

CATCHMENT_M = 800
FETCH_RADIUS_M = 1200  # must exceed the cutoff with margin, so the isochrone isn't clipped at the fetch boundary
EDGE_BUFFER_M = 20  # approximates how far a building/entrance can be from the street centreline
CRS_METRES = "EPSG:27700"  # British National Grid -- real metres, suited to Great Britain

# %%
ranking = pd.read_csv(PROC_DIR / "catchment_new_access.csv")
top8 = ranking.head(8).reset_index(drop=True)
print(f"Fetching street-network isochrones for {len(top8)} candidates...")

# %%
to_bng = Transformer.from_crs("EPSG:4326", CRS_METRES, always_xy=True)

rows = []
for _, st in top8.iterrows():
    print(f"  {st['name']}...", end=" ", flush=True)
    G = ox.graph_from_point((st["lat"], st["lon"]), dist=FETCH_RADIUS_M, network_type="walk")
    Gp = ox.project_graph(G, to_crs=CRS_METRES)

    px, py = to_bng.transform(st["lon"], st["lat"])
    center_node = ox.distance.nearest_nodes(Gp, px, py)

    lengths = nx.single_source_dijkstra_path_length(Gp, center_node, cutoff=CATCHMENT_M, weight="length")
    if not lengths:
        raise RuntimeError(f"No reachable streets found for {st['name']} -- stopping rather than guessing.")
    sub = Gp.subgraph(lengths.keys())

    bufs = []
    for u, v, data in sub.edges(data=True):
        geom = data.get("geometry")
        if geom is None:
            geom = LineString([(Gp.nodes[u]["x"], Gp.nodes[u]["y"]), (Gp.nodes[v]["x"], Gp.nodes[v]["y"])])
        bufs.append(geom.buffer(EDGE_BUFFER_M))
    for node in sub.nodes:
        bufs.append(Point(Gp.nodes[node]["x"], Gp.nodes[node]["y"]).buffer(EDGE_BUFFER_M))

    polygon = unary_union(bufs)
    circle_area = 3.14159265 * CATCHMENT_M**2
    print(f"{len(lengths)} reachable nodes, isochrone area {polygon.area/1e6:.3f} km^2 "
          f"({polygon.area/circle_area:.0%} of the 800m straight-line circle's area)")

    rows.append({
        "naptan_id": st["naptan_id"],
        "name": st["name"],
        "n_reachable_nodes": len(lengths),
        "isochrone_area_m2": polygon.area,
        "isochrone_wkt_bng": polygon.wkt,
    })

# %%
out = pd.DataFrame(rows)

# Row count and geometry-validity checks -- one isochrone per shortlisted
# candidate, and a failed OSM/Overpass fetch should stop the pipeline here,
# not silently hand Figure 4 a degenerate (zero-area) polygon to draw.
assert len(out) == 8, f"Stopping: expected 8 isochrones (top 8 candidates), got {len(out)}."
assert (out["n_reachable_nodes"] > 0).all(), "Stopping: a candidate has zero reachable street nodes."
assert out["isochrone_wkt_bng"].notna().all(), "Stopping: a candidate has no isochrone geometry."
assert (out["isochrone_area_m2"] > 0).all(), "Stopping: a candidate's isochrone has zero area."
print(f"CHECK OK: {len(out)} isochrones, all with reachable nodes and valid, positive-area geometry.")

out_path = PROC_DIR / "station_isochrones_network.csv"
out.to_csv(out_path, index=False)
print(f"Wrote {out_path}")
