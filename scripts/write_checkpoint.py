"""Generate the checkpoint text from saved results; enforce Canvas's format."""
import json
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
s=json.loads((ROOT/"results/run_summary.json").read_text())
m=pd.read_csv(ROOT/"results/metrics_2024.csv").set_index("method")
ols,pjm,week=m.loc["OLS"],m.loc["PJM"],m.loc["Last week"]
text=f'''# How close can course methods get to PJM demand forecasts?

## Group
coolmathkids: Dwight, Reider, Veda.

## Changes since the proposal
Following the feedback, we compare all methods on identical 2024 hours, use paired weekly-block bootstrap intervals, and audit UTC alignment and daylight saving. No weather inputs. We keep 2025 for the final test.

## Data
EIA-930 PJM: {s["study_rows_2019_2024"]:,} hourly observations for 2019-2024, plus 4,417 historical rows from July-December 2018 for initial lags. Target: demand (MW). Selected inputs: hour, weekday, month, federal-holiday indicator, and demand lagged 48, 72, 168 elapsed hours (7 variables; 44 encoded columns). Missing and EIA-flagged demand is excluded, never replaced by imputed values. Final fit: {s["training_rows"]:,} rows. Common 2024 evaluation: {s["validation_scored_hours"]:,}/{s["validation_expected_hours"]:,} hours; {s["validation_excluded_hours"]} excluded for missing actuals, forecasts, or lag inputs (overlapping reasons).

## Split
Five expanding-window, time-ordered CV folds: validation quarters from 2022 Q4 through 2023 Q4, each trained on earlier data beginning in 2019 with a 48-hour embargo. Refit before 2024 with the same embargo; score 2024 as development validation. No shuffling. Seed 4020 for bootstrap; OLS/CV deterministic. No 2025 operating data downloaded or scored.

## Baseline
Ordinary least squares with calendar terms. Lag-set grid: {{48}}, {{48,168}}, {{48,72,168}} hours. CV minimizes pooled hourly MAPE and selects {{48,72,168}} ({s["cv_selection_mape"]:.3f}% CV MAPE). Scaling is fitted within each training fold. Benchmarks: same local clock hour last week and PJM's published day-ahead forecast. At DST, duplicated prior clock hours are averaged; a nonexistent prior clock hour uses the 168-hour lag.

## Result
2024 MAPE: OLS {ols.mape_percent:.3f}% (95% interval {ols.mape_ci_low:.3f}-{ols.mape_ci_high:.3f}%); last week {week.mape_percent:.3f}% ({week.mape_ci_low:.3f}-{week.mape_ci_high:.3f}%); PJM {pjm.mape_percent:.3f}% ({pjm.mape_ci_low:.3f}-{pjm.mape_ci_high:.3f}%). OLS MAE: {ols.mae_mw:,.0f} MW. OLS minus PJM: {ols.gap_to_pjm_pp:.3f} percentage points (95% paired interval {ols.gap_ci_low:.3f}-{ols.gap_ci_high:.3f}). We use 5,000 moving-block resamples of seven consecutive local days, pairing methods and weighting by valid hours. Intervals condition on fitted models, not future-year performance.

## Issues found
Seven nonmissing historical actuals were EIA-flagged anomalies; their replacements equal PJM forecasts, so using them as truth would bias evaluation. UTC timestamps are unique and complete. 2024 has 47 missing actuals and 48 missing forecasts. All lagged observations precede the assumed previous-day-noon issue time. Revised historical data do not establish exact real-time availability.

## Next steps
Proposed division before November 16: Reider checks data and reproducibility; Dwight tunes ridge/lasso in forward folds; Veda develops the paper outline and limitations; all review figures and explanations. Freeze final choices before opening 2025.

## Code
https://github.com/reiderEV/reider_dwight_ese4020/tree/baseline-checkpoint
'''
expected=['Group','Changes since the proposal','Data','Split','Baseline','Result','Issues found','Next steps','Code']
actual=[line[3:] for line in text.splitlines() if line.startswith('## ')]
assert actual==expected
assert len(text.split())<500, len(text.split())
(ROOT/"submission/baseline.txt").write_text(text,encoding="utf-8")
print(f"baseline.txt: {len(text.split())} words; headings match Canvas")
