# %%
# Download the Royal Holloway Zenodo dataset of London Underground stations,
# which is the most current *structured* source we found for step-free
# status (as of December 2025) -- see data/SOURCES.md for why TfL's own
# canonical step-free feed (lrad-v2.xml) could not be used: it currently sits
# behind a Cloudflare Access login wall despite being linked from TfL's own
# API documentation as open data.
#
# This is a third-party compilation, not a TfL product -- used here as the
# best available current source, cross-checked against TfL's own live
# AccessViaLift flag in script 04, not taken on faith alone.
#
# Record: https://zenodo.org/records/18313509
# Licence: CC BY 4.0 (Williams, 2026)
import hashlib
from datetime import date
from pathlib import Path

import truststore

truststore.inject_into_ssl()
import requests

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
TODAY = date.today().isoformat()

# md5 as published on the Zenodo record page/API for this file -- checked
# after download so a corrupted or silently-changed file is caught, not
# used by accident.
EXPECTED_MD5 = "b3d552fba1cacad6be9ac88b40c7e23f"

FILES = {
    "london_underground_metadata.csv": f"zenodo_london_underground_metadata_{TODAY}.csv",
    "README.md": f"zenodo_README_{TODAY}.md",
}

# %%
for remote_name, local_name in FILES.items():
    url = f"https://zenodo.org/records/18313509/files/{remote_name}?download=1"
    resp = requests.get(url, timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(
            f"Zenodo download failed for {remote_name}: HTTP {resp.status_code}"
        )
    out_path = RAW_DIR / local_name
    out_path.write_bytes(resp.content)
    print(f"{remote_name} -> {out_path.name} ({len(resp.content)} bytes)")

    if remote_name == "london_underground_metadata.csv":
        md5 = hashlib.md5(resp.content).hexdigest()
        if md5 != EXPECTED_MD5:
            raise RuntimeError(
                f"Checksum mismatch for {remote_name}: got {md5}, "
                f"expected {EXPECTED_MD5} (file may have changed or been corrupted)"
            )
        print(f"  checksum OK ({md5})")

# %%
print("Done.")
