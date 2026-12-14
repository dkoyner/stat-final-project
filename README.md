# PJM demand forecasting without weather inputs

## November 30 Analysis Complete revision

The updated [draft PDF](analysis_complete/draft.pdf) and [reproduction package](analysis_complete/README.md) use the raw files provided November 30. They include the prior-day 13:30 Eastern archive benchmark, expanded model searches, a frozen 2025 course-model evaluation, paired intervals, and month/hour/high-load diagnostics. The editable LaTeX and complete analysis outputs are under `analysis_complete/`.

On 8,737 eligible 2025 hours, the frozen interaction regression has 5.76% MAPE versus PJM's 1.67%, a paired gap of 4.10 points [3.59, 4.63]. The paper documents the interaction fit's numerical singular-value truncation and the prior PJM-only exposure to the test year. These results supersede the older EIA checkpoint below.

## Archived November 9 checkpoint

ESE 4020 final project for **coolmathkids**: Dwight, Reider, and Veda.

The November 9 baseline checkpoint is implemented and reproducible. Ordinary
least squares improves on a same-clock-hour-last-week forecast on 2024 development
validation, but remains less accurate than PJM's published day-ahead forecast.
These archived checkpoint results preceded the November 30 course-model test evaluation.

## Checkpoint results

All methods use the same **8,595 of 8,784** hourly observations in 2024. Lower is better.
Intervals are 95% percentile intervals from 5,000 paired seven-day moving-block
bootstrap replicates, seed 4020.

| Method | MAPE (%) | 95% interval | MAE (MW) | MAPE gap to PJM (percentage points) |
|---|---:|---:|---:|---:|
| Same local hour last week | 9.285 | 7.921–10.454 | 8,929 | 5.715 [4.396, 6.827] |
| Ordinary least squares | 5.900 | 5.314–6.493 | 5,666 | 2.331 [1.809, 2.858] |
| PJM published forecast | 3.570 | 3.408–3.746 | 3,313 | 0 |

![2024 baseline results](submission/baseline.png)

These are development-year results, not final-test estimates. The intervals
condition on the fitted models and the observed 2024 regime.

## Reproduce

Use Python 3.12 in a clean environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\download_data.py
.\.venv\Scripts\python.exe scripts\run_baseline.py
.\.venv\Scripts\python.exe scripts\write_checkpoint.py
.\.venv\Scripts\python.exe -m pytest tests -q
```

On macOS/Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.
The initial run used an existing Python 3.12.7 Anaconda environment; exact package
versions appear in `results/run_summary.json` and `requirements.txt`.

The downloader needs internet access, makes no API-key requests, and downloads
13 official EIA six-month CSVs (2018 H2 through 2024 H2). The original files are
large and stay in the ignored `data/raw/` cache. Subsequent runs use that cache.
`data/manifest.json` records source URLs, file hashes, and the download timestamp;
`data/processed/pjm_2018h2_2024.csv` contains just the required PJM columns.
No downloader in this checkpoint requests 2025.

## Deliverables

- `submission/baseline.txt`: 394-word checkpoint in the exact required heading order.
- `submission/baseline.png`: annual MAPE with uncertainty and error by local hour.
- `submission/early_draft.txt`: data summary, baseline evidence, and paper outline for November 16.
- `results/metrics_2024.csv`: full-precision scores and paired intervals.
- `results/predictions_2024.csv`: all common-hour predictions for independent scoring.
- `results/cv_folds.csv` and `cv_summary.csv`: every candidate/fold result.
- `results/row_audit.csv`: hour-by-hour exclusion flags; overlapping reasons are explicit.
- `results/source_flagged_anomalies.csv`: corrupted source measurements excluded from truth.
- `results/bootstrap_sensitivity.csv`: seven-, fourteen-, and twenty-eight-day intervals.
- `docs/methodology.md`: timestamp, availability, split, and inference conventions.
- `docs/project_requirements.md`: remaining milestones and submission rules.
- `docs/ai_use.md`: accurate assistance log and suggested disclosure.

## Model and validation

The model uses categorical hour, weekday, and month, a US federal-holiday
indicator, and demand at exact UTC lags. Five expanding training folds validate
on 2022 Q4 through 2023 Q4. The grid compares lag sets {48}, {48,168}, and
{48,72,168} hours. Pooled validation MAPE selects all three lags (5.325% CV MAPE).
All learned scaling stays inside each fold. The refit uses 43,370 valid training
rows from 2019–2023, with a 48-hour embargo before the 2024 boundary. Its weights
remain fixed throughout 2024; historical 2024 demand may enter later forecasts
only through the allowed lags. There are 7 source variables and 44 encoded
predictors plus an intercept.

## Important data findings

Seven nonmissing demand readings were flagged and imputed by EIA; some exceed
one billion MW. Their imputed replacements equal PJM's forecast. We never use
these replacements as ground truth or model inputs. Missing/flagged target and
lag values are excluded rather than interpolated across future observations.

UTC timestamps are complete and unique, including DST transitions. In 2024,
22 missing actuals occur on March 10 and 25 on November 3. There are 48 missing
PJM forecasts. Applying all target, benchmark, and lag requirements excludes
189 hours in total. Results therefore describe the available common-hour sample,
not all hours including the missing DST observations.

EIA's data are public domain with attribution. This code uses the reported
historical series as downloaded on November 9, 2026, rather than archived
real-time vintages. Lag timestamp checks cannot establish historical publication
or revision availability. PJM uses a richer information set; this experiment
does not isolate the causal value of weather.

## Sources

- [EIA Hourly Electric Grid Monitor](https://www.eia.gov/electricity/gridmonitor/)
- [EIA data definitions, hour-ending convention, availability, and quality notes](https://www.eia.gov/electricity/930-content/about.html)
- [EIA copyright and reuse terms](https://www.eia.gov/about/copyrights_reuse.php)

The original six-month data are EIA information products. Credit: U.S. Energy
Information Administration, downloaded November 9, 2026. The analysis and figure
are course-project outputs and are not endorsed by EIA or PJM.
