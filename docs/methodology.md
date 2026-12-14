# Methodology and audit notes

## Forecast task

Predict hourly integrated PJM demand using calendar variables and historical
demand only. The primary score is 100 times the mean of |prediction - actual| /
actual, in percent. MAE is reported in MW. PJM's reported day-ahead forecast is
an external benchmark, never an input to the fitted model.

## Time identity and availability

EIA timestamps label the END of each hour. The unique key is UTC hour-ending
time. Calendar covariates and operating-year splits come from UTC time minus
one elapsed hour, converted to America/New_York. Thus the hour ending at local
midnight on January 1 belongs to December 31. The final input timestamp is
2025-01-01 05:00 UTC; this is the final hour of the 2024 operating year, not a
2025 test observation. Derived operating dates match every EIA Data Date.

Demand lags use timestamp lookup at t-48, t-72, and t-168 elapsed hours. They do
not shift a table after deleting missing rows. Calendar terms use US Eastern
civil time, so hour-of-day shifts in UTC at DST. For a conservative day-ahead
schedule, each day's complete forecast is assumed issued at noon of the
previous local calendar day. Each lagged hour ends, with a one-hour reporting
allowance, before that issue time. Every training fold also ends at least 48
hours before its validation boundary. These are timestamp constraints, not
proof of historical data-vintage availability.

The seasonal benchmark uses the same LOCAL clock-hour interval seven calendar
days earlier. If that prior clock hour occurs twice in autumn, both actuals
must be valid and are averaged. If it does not exist at the spring transition,
use the exact 168-hour lag. Missing actuals are never filled by that fallback.
These conventions are fixed and tested, rather than selected for low error.

## Cleaning

Preserve the original CSV fields. Mask demand if nonfinite, nonpositive, or
accompanied by an EIA imputed-demand value. Do not use the adjusted-demand
column: replacements for the seven nonmissing anomalies equal the forecast
being evaluated. Missing demand remains missing. The same mask applies to
historical feature values. Require a positive finite PJM forecast on scored
hours. The three methods are evaluated on the intersection of valid targets,
all candidate lag values, seasonal predictions, and PJM forecasts.

The downloaded sample has 57,025 rows, including 4,417 warm-up rows in 2018 H2.
The 2019–2024 study comprises 52,608 timestamps. No UTC timestamps are duplicated
or absent. Missing measurements differ from absent timestamp records.

For 2024 there are 47 missing actuals, 48 missing forecasts, and no EIA-flagged
nonmissing actuals. The 47 missing actuals are concentrated on March 10 (22)
and November 3 (25). Their impact propagates into lagged predictions. The
189 total excluded evaluation hours are the UNION of all exclusion reasons,
not the sum of marginal counts. See row_audit.csv for exact membership.

## Selection and fit

Five forward validation windows are 2022 Q4 and each quarter of 2023. Training
expands from January 2019 and stops 48 hours before each fold boundary. Score
the same valid hours across lag candidates. The selection objective weights
fold MAPE by validation row count (pooled hourly MAPE). Break ties by the fixed
grid order. Calendar categories are predefined: 24 hours, seven weekdays,
twelve months. Drop one category per factor. The holiday indicator and lag
values are scaled using training-only means and standard deviations inside
a scikit-learn Pipeline.

CV MAPE: {48} = 5.590%; {48,168} = 5.335%; {48,72,168} = 5.325%.
Refit the selected OLS on eligible 2019–2023 data with the same boundary gap.
Its last training hour ends 2023-12-30 05:00 UTC. Do not refit during 2024.
The fixed final model may use newly available 2024 observations as LAG INPUTS,
which is a rolling day-ahead simulation, not fitting on validation outcomes.

## Uncertainty

Aggregate each method's absolute and percentage-error SUMS and the number of
matched valid hours by local calendar day. Uniformly sample starting dates
for contiguous non-circular seven-day blocks. Concatenate enough blocks and
truncate to 366 sampled days. All methods share the same resampled days.
Divide summed errors by summed valid-hour counts, preserving the hourly
estimand despite missing measurements and 23/25-hour dates. There are 5,000
replicates and one fixed seed (4020). Report the 2.5th and 97.5th percentiles.
For differences, subtract paired replicate scores, not separately constructed
interval endpoints. Zero-observation days remain on the calendar timeline.

This moving-block bootstrap assumes dependence beyond the block length is
small enough for an approximation. Annual seasonality and nonstationarity can
limit coverage. Endpoint inclusion in non-circular blocks is unequal. The
14-/28-day sensitivity intervals are saved, and OLS minus PJM remains positive.
Intervals condition on fixed fitted models and common observed hours; they do
not include training-set variability, hyperparameter selection uncertainty,
missing-day outcomes, or transfer to another year. No iid-hour standard error
is used, and the five training-overlapping CV folds are not treated as
independent replicates for an error bar.

## Limitations and interpretation

The study evaluates course methods without weather against an operational
forecast with a different information set. A gap cannot be attributed solely
to weather. Historical EIA values may be revised; an operational replay with
archived vintages is outside this checkpoint. Federal holidays are a proxy
for calendar effects, not a precise measure of changes in commercial activity.
2024 is development validation. Final claims require a single untouched 2025
evaluation after method choices and reporting conventions are frozen.
