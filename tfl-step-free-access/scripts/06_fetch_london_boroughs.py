# %%
# Fetch London borough boundaries, for the shaded basemap behind the station
# dots on Figure 1 -- matching the look (and the exact source/licence) of the
# brief's own example Figure 1, which cites "Boundaries from Greater London
# Authority and Ordnance Survey Open Data, OGL v3.0".
import json
from datetime import date
from pathlib import Path

import requests
import truststore

truststore.inject_into_ssl()

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
TODAY = date.today().isoformat()

# %%
# --- Fetch: GLA's own "London Borough" layer -------------------------------
# Official polygons with a reference code linking to national statistics;
# copyright text on the service itself reads "Ordnance Survey Open Data --
# Contains public sector information licensed under the Open Government
# Licence v3.0" -- the same source/licence pairing the brief's Figure 1 uses.
URL = (
    "https://gis.london.gov.uk/arcgis/rest/services/apps/planning_data_map_02/"
    "FeatureServer/301/query"
)
params = {"where": "1=1", "outFields": "*", "outSR": "4326", "f": "geojson"}

resp = requests.get(URL, params=params, headers={"Accept": "application/json"}, timeout=30)
resp.raise_for_status()
geojson = resp.json()

if "error" in geojson:
    raise RuntimeError(f"GLA ArcGIS service returned an error: {geojson['error']}")

n_features = len(geojson.get("features", []))
if n_features != 33:
    raise RuntimeError(
        f"Expected 33 London boroughs + City of London, got {n_features} -- "
        f"stopping rather than plotting a silently incomplete basemap."
    )

out_path = RAW_DIR / f"gla_london_boroughs_{TODAY}.geojson"
out_path.write_text(json.dumps(geojson), encoding="utf-8")
print(f"Fetched {n_features} borough polygons -> {out_path}")

names = sorted(f["properties"]["name"] for f in geojson["features"])
print("Boroughs:", ", ".join(names))
