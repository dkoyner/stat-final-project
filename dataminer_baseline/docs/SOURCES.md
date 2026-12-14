# Sources

Every dataset in this package, where it came from, and how it was obtained.
Compiled 2026-11-09.

## Course-design choice

Course project may use both sources; Data Miner 2 chosen as primary for
metered actuals and full forecast-vintage history (per Dwight, 2026-11-09).

## 1. PJM Data Miner 2 (primary)

- API: https://api.pjm.com/api/v1/ — subscription "Data Miner 2
  Non-Member API", account **dkoyner** (Dwight Koyner), provisioned
  2026-11-06. Access note: *Data Miner 2 Non-Member subscription,
  account dkoyner — do not redistribute the API key (not included).*
  The key was used only through PJM's credential system; it appears
  nowhere in this package, its files, or its build logs.
- Rate discipline: non-member limit ≈ 6 connections/minute; all pulls
  paced at ~10.5 s with 50,000-row pages, one puller at a time.

### Feeds used

| Feed | What | Coverage in this package |
|---|---|---|
| `hrl_load_metered` | Hourly metered load by zone (MW). Feed metadata `firstAvailable` 1993-01-01. | All zones 2023-01-01 → 2026-11-04 (banked 2026-11-06, 1,010,880 rows); RTO-only 2019–2022 extension pulled 2026-11-09 (35,064 rows). |
| `load_frcstd_hist` | Historical load forecasts — every vintage, by forecast area. Metadata `firstAvailable` 2011-01-01. Forecasts issued roughly every 6 h starting ~1 day before the target hour (observed: up to 11 vintages/hour, leads −1.75 h to +46.25 h). | All areas (banked, 2,766,225 rows); RTO-only 2019–2022 extension pulled 2026-11-09 (261,676 rows). |
| `load_frcstd_7_day` | Current operational seven-day load forecast (a distinct feed from the history feed). | One live snapshot pulled 2026-11-09: the whole feed is a single current vintage (4,200 rows across 25 areas); the RTO aggregate — named **RTO_COMBINED** in this feed, not "RTO" — is shipped (168 rows, target hours 2026-11-09 → 2026-11-15, evaluated 2026-11-09 15:47:15 EPT). |

### 2019 extension probes (2026-11-09) — outcome: SUCCESS, no archive wall

Feed metadata lists deep `firstAvailable` dates (metered 1993, forecasts
2011), but some Data Miner feeds archive after ~2 years, so both feeds
were probed before pulling:

- `hrl_load_metered`, zone = RTO, Jan 2019: **HTTP 200**, totalRows 744
  (31 days × 24 h — complete). Full-year queries then returned exactly
  8,760 / 8,784 / 8,760 / 8,760 RTO rows for 2019 / 2020 / 2021 / 2022.
- `load_frcstd_hist`, forecast_area = RTO, Jan 2019: **HTTP 200**,
  totalRows 5,580. Full years: 65,414 / 65,623 / 65,376 / 65,263 rows.

No refusal was encountered, so no EIA substitution was needed for
2019–2022: the panel is PJM-sourced for actuals in all seven years.

Notes from the pulls: the `load_frcstd_7_day/metadata` path returns
HTTP 404 under that exact slug although the data endpoint works (the
catalog lists the feed; its self-link metadata href resolves
differently). One HTTP 429 (rate limit) was returned during rapid
manual probing of the 7-day feed; after a short pause the same query
succeeded — the paced bulk pulls never hit it.

## 2. EIA-930 — Hourly Electric Grid Monitor (fallback + cross-check)

- Source files: the six-month BALANCE extracts at
  https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/
  `EIA930_BALANCE_<YYYY>_<Jan_Jun|Jul_Dec>.csv` for 2019–2025
  (14 files, ≈615 MB total, downloaded 2026-11-09). Product page:
  https://www.eia.gov/electricity/gridmonitor/
- License: EIA data is a U.S. government work in the **public domain**;
  anyone may use and redistribute it —
  https://www.eia.gov/about/copyrights_reuse.php
- What was kept: rows with Balancing Authority = `PJM`, all columns
  (61,368 rows of 3,848,038 total). Stamps are **hour-ending**:
  "Local Time at End of Hour" is Eastern local time; "UTC Time at End
  of Hour" is the unambiguous anchor the panel builder used
  (hour-beginning = UTC end − 1 h).
- Known wrinkle: the Jul_Dec file for each year contains that year's
  Jul 1 00:00 UTC hour (the last hour of June, local time) — the merged
  file is exact, with zero duplicate stamps across all 14 files.
- EIA's published `Demand (MW)` contains 9 grossly corrupt values
  (worst: 2,147,480,000 MW — a 2³¹-scale keying artifact, 2021-10-19);
  EIA's own `(Adjusted)` column carries plausible values for those
  hours. Details in DATA_QUALITY.md. The panel never relies on EIA
  where PJM metered exists, so the panel is unaffected.

## 3. Analysis precedent (context only)

`analysis_precedent/` — Luna's exploratory analysis of 2026-11-08 from
an unrelated project, run on the same two Data Miner feeds
(2023–2026 window): FINDINGS.md, load_forecast_error.csv,
cut1_forecast_error.py. Included as a methods precedent and a sanity
benchmark (DA24 RTO MAPE ≈ 1.65%, four-year average). It is **not**
course work and not a course result.
