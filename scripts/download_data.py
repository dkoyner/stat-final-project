"""Download public EIA-930 balance files through 2024; never request the holdout.

Large originals are cached locally and ignored by Git. A source manifest records
SHA-256 checksums. Only PJM columns needed for this project are extracted.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import time
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
BASE = "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/"
COLUMNS = ["Balancing Authority", "Data Date", "Hour Number",
           "Local Time at End of Hour", "UTC Time at End of Hour",
           "Demand Forecast (MW)", "Demand (MW)",
           "Demand (MW) (Imputed)", "Demand (MW) (Adjusted)"]

def fetch(item):
    year, half = item
    if year > 2024:
        raise ValueError("2025 is locked: checkpoint downloads stop at 2024")
    name = f"EIA930_BALANCE_{year}_{half}.csv"
    path = RAW / name
    if not path.exists():
        for attempt in range(3):
            try:
                with requests.get(BASE + name, stream=True, timeout=(20, 90)) as r:
                    r.raise_for_status()
                    with path.with_suffix(".part").open("wb") as f:
                        for chunk in r.iter_content(1024 * 1024):
                            f.write(chunk)
                path.with_suffix(".part").replace(path)
                break
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
    digest = hashlib.file_digest(path.open("rb"), "sha256").hexdigest()
    pieces = []
    for chunk in pd.read_csv(path, usecols=COLUMNS, chunksize=100000, low_memory=False):
        pieces.append(chunk.loc[chunk["Balancing Authority"].eq("PJM")].copy())
    data = pd.concat(pieces, ignore_index=True)
    if data.empty:
        raise ValueError(f"No PJM rows in {name}")
    data["source_file"] = name
    metadata = {"file": name, "url": BASE + name, "bytes": path.stat().st_size,
                "sha256": digest, "pjm_rows": len(data)}
    print(f"{name}: {len(data):,} PJM hours", flush=True)
    return data, metadata

def main():
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    # 2018 H2 is used solely to provide historical lags at the start of 2019.
    items = [(2018, "Jul_Dec")] + [(y, h) for y in range(2019, 2025)
                                    for h in ("Jan_Jun", "Jul_Dec")]
    with ThreadPoolExecutor(max_workers=3) as pool:
        parts = list(pool.map(fetch, items))
    combined = pd.concat([p[0] for p in parts], ignore_index=True)
    out = OUT / "pjm_2018h2_2024.csv"
    combined.to_csv(out, index=False)
    manifest_path = ROOT / "data" / "manifest.json"
    prior = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    manifest = {"retrieved_utc": prior.get("retrieved_utc", datetime.now(timezone.utc).isoformat()),
                "source": "U.S. Energy Information Administration, Form EIA-930",
                "terms": "https://www.eia.gov/about/copyrights_reuse.php",
                "holdout_2025_requested": False,
                "files": [p[1] for p in parts],
                "extracted_sha256": hashlib.file_digest(out.open("rb"), "sha256").hexdigest()}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(combined):,} rows to {out}", flush=True)

if __name__ == "__main__":
    main()
