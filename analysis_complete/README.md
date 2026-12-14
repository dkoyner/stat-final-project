# ESE 4020 — Analysis and paper/video draft

This revision uses the PJM raw forecast-vintage and metered-load files provided November 30. It updates the actual November 16 Canvas draft and addresses the November 24 instructor feedback. The November 30 Analysis Complete version is retained as `draft.pdf`.

## Paper and Video Draft — December 4, 2026

Upload **`paper.pdf`** to the Canvas Paper and Video Draft assignment by **December 4, 2026 at 11:59 PM Eastern**. It contains the video link below the author names on the first page. This checkpoint is ungraded but required, with one submission per group; Dwight submits under the alphabetical-surname rule. Preparing these files does not submit them to Canvas.

Video: [PJM project presentation](https://www.youtube.com/watch?v=OA7ElgTJlOw). YouTube displays it as unlisted, with a duration of 3:56; the page was accessible without signing in on December 4. The analysis and reported results are unchanged from the November 30 revision.

The final paper and video are due December 11, 2026 at 11:59 PM Eastern, with no late submission window.

## Deliverables

- `paper.pdf`: December 4 submission copy, with the video link on page one; six pages of main text plus one page of references and contributions/AI assistance.
- `source/paper.tex`: editable source for the paper/video submission, sharing the existing style and figures.
- `draft.pdf`: six pages of main text plus one page of references and a brief contributions/AI statement; official NeurIPS 2026 preprint style. The reproduction record is in this README.
- `source/draft.tex`, `source/neurips_2026.sty`, `source/figures/`: editable source and vector figures.
- `analysis/`: executable analysis, frozen protocol, all tuning scores, saved predictions, complete numerical summaries and verification records.

## Data source context

PJM Data Miner 2 is PJM's portal for public electricity-market and grid data. Its data feeds can be searched and filtered through a web interface or queried programmatically through an API. See [PJM's platform overview](https://www.pjm.com/markets-and-operations/etools/data-miner-2/).

This project uses [Hourly Metered Load](https://dataminer2.pjm.com/feed/hrl_load_metered) for actual system demand and [Historical Load Forecasts](https://dataminer2.pjm.com/feed/load_frcstd_hist) for PJM's own forecast archive, filtering both to the PJM-wide RTO aggregate. The history feed retains multiple forecast versions and their evaluation timestamps for each target hour. Those timestamps make it possible to select the latest archived version evaluated by the previous day's 13:30 Eastern cutoff. They do not establish when a forecast was received in another operational system. Dwight supplied the metered-load and forecast archives obtained through Data Miner 2.

## Main result

On the same 8,737 eligible hours in 2025, interaction regression has **5.76498% MAPE** and the prior-day 13:30 Eastern PJM benchmark has **1.66810%**. Their paired gap is **4.09687 percentage points**, with 95% weekly-block interval **[3.58734, 4.62722]**. The interaction model improves on additive OLS by **0.26943 points [0.21148, 0.32934]**.

The high-load threshold was fixed before test scoring at the final training-set 90th percentile, 110,969.816 MW. On 1,462 eligible high-load test hours, the interaction gap to PJM is 6.03589 points [4.79882, 7.37434].

## Feedback addressed

| Instructor request | Change |
|---|---|
| Primary prior-day 13:30 Eastern cutoff | Latest eligible RTO archive vintage selected; no EIA substitution; explicit common-hour coverage and missing dates. |
| Widen ridge and both forest grid dimensions | Ridge alphas 0.01 through 10,000,000; depths 8/16/32/unlimited crossed with leaves 1/5/20/80; all choices use five expanding quarterly folds through 2023. |
| Paired weekly intervals on model gaps | All primary model/PJM and model/OLS comparisons include paired 95% intervals; 14/28-day sensitivity included. |
| State development selection optimism | Six-way 2024 selection is explicitly distinguished from the frozen course-model test. |
| Inspect peak-load hours | Fixed training-derived threshold, common-hour subset comparisons and intervals. |
| Month/hour plots and restrained weather interpretation | Both years plotted with OLS baseline and pointwise bands; no causal claim about weather. |
| Holidays | One descriptive sentence; 11 independent dates are too few for a reliable holiday interval. |
| Related work, limitations, reproducibility | Added forecasting and weather-load references, limitations, and an accompanying analysis package with run instructions. |
| Freeze and score 2025 | Timestamped freeze precedes course-model test predictions; all six models retained; no test retuning. |

## Numerical detail that matters

The original interaction result is reproduced by scikit-learn 1.9.1's dense `LinearRegression(tol=1e-6)`. That tolerance is a relative singular-value cutoff. It retains all 44 directions in additive OLS but 176 of 182 in the final interaction fit. This is **truncated least squares**, not unrestricted full-rank interaction OLS. The paper now says so, and does not attribute the gain to calendar interactions alone. The default was made explicit in the delivered constructor without changing the saved predictions. An independent centered NumPy least-squares calculation with the same cutoff agrees to less than 0.000001 MW.

The source package had previously included an unrelated PJM-only analysis involving 2025. The paper therefore does not claim that every aspect of the dataset was completely unseen. The course-model choices were frozen before their 2025 evaluation.

## Reproduction record

Every raw file matches its supplied SHA-256 manifest; panel actuals match the raw meters; all 65,389 RTO forecast versions for 2024 match an independent public-archive export.

The protocol was frozen at **2026-11-30 21:59:30 UTC**, before the course-model test evaluation. The later raw-file reconciliation changed input paths and timestamp parsing only; it did not change the selected models, cutoff, diagnostics or scoring rule. No test-year retuning was performed.

The numerical audit found that scikit-learn 1.9 applies its default `1e-6` tolerance to dense least squares. That tolerance was made explicit in the delivered constructor without changing predictions or the frozen model. NumPy independently reproduced both regression fits to within `1e-6` MW using the same centered design and cutoff; see the numerical detail above for the retained ranks.

The implementation uses Python 3.12, NumPy 2.5.5, pandas 3.0.1, scikit-learn 1.9.1 and Matplotlib 3.11.2. Additional pinned dependencies are in `requirements.txt`.

| Record in `analysis/` | Contents |
|---|---|
| `frozen_protocol.json` | Timestamped pre-test choices and input hashes. |
| `latest_main_reconciliation.json` | Checks against the raw files added to main. |
| `test_run_record.json` | Test-run timestamp, settings and prediction hash. |
| `verification.json` | Independent numerical and forecast-timing checks. |
| `cv_progress.json` | Full cross-validation fold scores. |
| `selected_development.json` | Chosen hyperparameters. |
| `results.json` | All point estimates and confidence bounds used in the paper. |

## Reproduce

Place this folder at `analysis_complete/` alongside the provided `dataminer_baseline/` data folder. The scripts detect that layout. Alternatively set the `PJM_REPO` environment variable to the parent folder containing `dataminer_baseline/`. Raw subscription files are not included in this revision package.

Use Python 3.12 and install the versions in `requirements.txt`. From the repository root:

```text
python analysis_complete/analysis/development.py
python analysis_complete/analysis/archive.py
python analysis_complete/analysis/reconcile_latest.py
python analysis_complete/analysis/final_analysis.py
python analysis_complete/analysis/verify_results.py
python analysis_complete/analysis/figures.py
python analysis_complete/analysis/build_paper.py
```

`development.py` resumes the saved CV grid rather than refitting cached candidates. Delete its cache only in a separate reproduction copy if a full independent CV rerun is wanted. `final_analysis.py` reuses saved test predictions; it only fits the frozen models if that prediction file is absent. Preserve the original `frozen_protocol.json`: `freeze.py` intentionally refuses to overwrite it. An independent rerun should be performed in a copy so the original timestamped evidence remains intact.

Compile `source/draft.tex` with Tectonic or another compatible LaTeX installation, keeping `neurips_2026.sty` and `source/figures/` beside it. For example, from `analysis_complete/source`:

```text
tectonic draft.tex --outdir .. --keep-logs
tectonic paper.tex --outdir .. --keep-logs
```

`forecast_vintages_2024.csv` is the independently downloaded public archive export used only for reconciliation. Primary analysis reads the supplied data files at:

```text
dataminer_baseline/panel/pjm_hourly_panel_2019_2025.csv
dataminer_baseline/raw_pjm_split/
```

## Checks completed

- All raw-file SHA-256 values match the latest main manifest.
- All 65,389 2024 RTO vintages match the independent public export.
- Development and test actuals match the latest raw meter files.
- Cutoff selection uses the latest eligible vintage and timezone-aware calendar deadlines.
- The newest lagged meter interval ends at least 12.5 hours before the cutoff in 2025.
- Independent NumPy regression and directly resampled hourly-block calculations reproduce the saved predictions and paired interval.
- All reported primary MAPE values were recomputed from saved predictions; the original test prediction hash remains unchanged.
- Final PDF rendered and visually inspected; six-page main-text limit met.

The output is a draft for the authors' review. The contribution and AI statements identify established work without claiming independent student verification.
