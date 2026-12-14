> Dwight's version of the baseline checkpoint, built on PJM Data Miner 2 instead of EIA-930. Kept separate from the EIA-based checkpoint at the repo root; numbers differ mainly because the PJM benchmark forecast is a different (more accurate) vintage.

# PJM next-day demand forecast — STAT 4020 project (coolmathkids)

How close can course methods get to PJM's own day-ahead demand forecast, using only calendar terms and demand at least 48 hours old (no weather)?

## Baseline checkpoint (9 Nov 2026)

| Method | 2024 MAPE (95% interval) | Gap to PJM |
|---|---|---|
| PJM day-ahead forecast | 1.58% (1.48 to 1.69) | n/a |
| Same hour last week | 9.45% (8.12 to 10.92) | 7.87 pts (6.57 to 9.30) |
| Linear regression, lags 48/72/168 h | 6.16% (5.55 to 6.80) | 4.58 pts (3.99 to 5.19) |

Lag set chosen by five forward (expanding-window) folds inside 2019–2023, with a 48-hour embargo: pooled MAPE 5.91% for {48}, 5.61% for {48,168}, 5.60% for {48,72,168}. Refit on 2019–2023, scored on all 8,784 hours of 2024. **2025 is the test year and is not scored anywhere yet.**
Intervals: paired weekly block bootstrap, 53 weeks, 10,000 resamples, seed 4020.

Why not EIA-930: its forecast column looks about one hour out of step with its demand column (shifting it one hour cuts its 2024 MAPE from 3.56% to 2.43%; its error by hour swings from about 2% midday to 6–7% around midnight), which overstates PJM's error and understates the gap.

## Files

- `baseline.txt`, `baseline.png` — the checkpoint submission.
- `code/01_baseline.py` — produces every number and the figure.
- `code/pjm_baseline.ipynb` — the same code as a notebook ([Colab copy with outputs](https://colab.research.google.com/drive/1Yx3yyqXQjyieGiaOGRETWe9RsQkojQYp)).
- `code/00_checks.py` — data checks (gapless UTC axis, DST days, panel vs raw, forecast lead times).
- `code/baseline_results.json`, `code/cv_folds.csv` — all computed results and every fold's score.
- `panel/pjm_hourly_panel_2019_2025.csv` — hourly panel: PJM metered load and PJM's forecast (vintage closest to 24 h ahead).
- `docs/` — sources and data-quality notes.

## Run

```
python -m venv .venv && .venv/bin/pip install -r code/requirements.txt
.venv/bin/python code/01_baseline.py
```

Lags are always taken on the UTC axis so that 48 hours is a true 48 hours across daylight saving changes.
