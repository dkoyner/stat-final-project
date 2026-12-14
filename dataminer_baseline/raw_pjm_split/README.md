# Raw PJM Data Miner 2 files

Pulled under Dwight's Data Miner 2 non-member subscription in November 2026. Private to this repo; do not republish. No API key is in any file.

The original files were too large for GitHub, so they are split by the year of the **target hour** (Eastern time) and gzipped. Every forecast version for a given hour is in the same file. Nothing was dropped or reformatted; `MANIFEST.csv` lists rows and a sha256 per file.

| Files | What | Coverage |
|---|---|---|
| `load_frcstd_hist_RTOonly_2019_2022.csv.gz` | Every forecast version PJM issued, grid total (RTO) only | target hours 2019–2022 |
| `load_frcstd_hist_allareas_<year>.csv.gz` | Every forecast version, all 11 forecast areas incl. RTO | 2023, 2024, 2025, 2026 (to Nov 6) |
| `hrl_load_metered_RTOonly_2019_2022.csv.gz` | Metered load, grid total (RTO) only | 2019–2022 |
| `hrl_load_metered_allzones_<year>.csv.gz` | Metered load, every zone and load area incl. RTO | 2023, 2024, 2025, 2026 (to Nov 4) |
| `pjm_2025_vintages_long_TESTYEAR.csv.gz` | All RTO forecast versions for 2025 target hours, with lead time already computed | 2025 |

**2025 is the test year.** Pick the forecast-timing rule using 2019–2024 files only. Open the 2025 and 2026 files once that rule is frozen.

The 2019–2022 files are RTO-only and the 2023+ files cover every area, so filter to `forecast_area == "RTO"` (forecasts) or `zone == "RTO"` (metered) before stacking years.

```python
import glob, pandas as pd
f = pd.concat(pd.read_csv(p) for p in sorted(glob.glob("raw_pjm_split/load_frcstd_hist_*20*.csv.gz")))
f = f[f.forecast_area == "RTO"]   # every RTO forecast version, 2019-2026
```

`code/00_checks.py` expects the original unsplit files in `raw_pjm/`. To rebuild them:

```python
import glob, os, pandas as pd
os.makedirs("raw_pjm", exist_ok=True)
for stem, out in [("load_frcstd_hist_allareas", "load_frcstd_hist"), ("hrl_load_metered_allzones", "hrl_load_metered")]:
    pd.concat(pd.read_csv(p, dtype=str) for p in sorted(glob.glob(f"raw_pjm_split/{stem}_*.csv.gz"))).to_csv(f"raw_pjm/{out}.csv", index=False)
for stem in ["load_frcstd_hist", "hrl_load_metered"]:
    pd.read_csv(f"raw_pjm_split/{stem}_RTOonly_2019_2022.csv.gz", dtype=str).to_csv(f"raw_pjm/{stem}_2019_2022.csv", index=False)
```
