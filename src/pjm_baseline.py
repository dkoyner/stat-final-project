"""PJM baseline: explicit time alignment, fold-local fitting, paired block intervals."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LinearRegression, Ridge, Lasso

ROOT = Path(__file__).resolve().parents[1]
TZ = "America/New_York"
SEED = 4020
LAG_GRID = [(48,), (48, 168), (48, 72, 168)]
ALL_LAGS = (48, 72, 168)
CAT_COLS = ["hour", "weekday", "month"]
DT_FORMAT = "%m/%d/%Y %I:%M:%S %p"


def clean_data(raw):
    """Keep UTC hour-ending identity; never use EIA-imputed targets or predictors."""
    data = raw.copy()
    data["end_utc"] = pd.to_datetime(data["UTC Time at End of Hour"], format=DT_FORMAT, utc=True)
    if data["end_utc"].duplicated().any():
        raise ValueError("Duplicate UTC hour-ending timestamps; resolve before modeling")
    data = data.set_index("end_utc").sort_index()
    for col in ["Demand (MW)", "Demand Forecast (MW)", "Demand (MW) (Imputed)"]:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data["demand_invalid"] = (~np.isfinite(data["Demand (MW)"]) |
                              data["Demand (MW)"].le(0) |
                              data["Demand (MW) (Imputed)"].notna())
    data["demand"] = data["Demand (MW)"].mask(data["demand_invalid"])
    data["pjm"] = data["Demand Forecast (MW)"].where(
        np.isfinite(data["Demand Forecast (MW)"]) & data["Demand Forecast (MW)"].gt(0))
    # A midnight hour-ending timestamp belongs to the previous operating day.
    local_start = (data.index - pd.Timedelta(hours=1)).tz_convert(TZ)
    data["date"] = local_start.tz_localize(None).normalize()
    data["hour"] = local_start.hour
    data["weekday"] = local_start.dayofweek
    data["month"] = local_start.month
    data["year"] = local_start.year
    reported_date = pd.to_datetime(data["Data Date"], format="%m/%d/%Y")
    if not data["date"].equals(reported_date.rename("date")):
        raise ValueError("EIA operating dates do not match UTC interval-start dates")
    if data["year"].max() > 2024:
        raise ValueError("Holdout lock: checkpoint code must not load 2025 operating dates")
    return data


def make_features(data):
    """Lags are timestamp lookups, never shifts over a row-filtered table."""
    frame = data.copy()
    for lag in ALL_LAGS:
        source = data.index - pd.Timedelta(hours=lag)
        frame[f"lag_{lag}"] = data["demand"].reindex(source).to_numpy()
        frame[f"source_{lag}"] = source
    local_start = (data.index - pd.Timedelta(hours=1)).tz_convert(TZ)
    wall = local_start.tz_localize(None)
    # Same local clock hour seven calendar days earlier. At autumn duplicates,
    # average both readings, requiring both to be valid. Spring nonexistent
    # predecessor falls back to the exact 168-hour lag (documented, deterministic).
    clock = pd.DataFrame({"wall": wall, "value": data["demand"].to_numpy()})
    grouped = clock.groupby("wall")["value"].agg(["mean", "count", "size"])
    prior = grouped["mean"].where(grouped["count"].eq(grouped["size"]))
    keys = wall - pd.Timedelta(days=7)
    weekly = prior.reindex(keys).to_numpy()
    absent_clock = ~keys.isin(prior.index)
    # Only substitute when the clock hour does not exist, not when demand is bad.
    weekly[absent_clock] = frame.loc[absent_clock, "lag_168"].to_numpy()
    frame["last_week"] = weekly
    frame["weekly_clock_fallback"] = absent_clock
    holidays = USFederalHolidayCalendar().holidays(start=frame["date"].min(), end=frame["date"].max())
    frame["holiday"] = frame["date"].isin(holidays).astype(int)
    # All next-day hourly forecasts are assumed issued at noon of the prior
    # LOCAL calendar day. Assume one-hour publication latency for lagged demand.
    issue_wall = frame["date"] - pd.Timedelta(days=1) + pd.Timedelta(hours=12)
    frame["issue_utc"] = pd.DatetimeIndex(issue_wall).tz_localize(TZ).tz_convert("UTC")
    for lag in ALL_LAGS:
        if not ((frame[f"source_{lag}"] + pd.Timedelta(hours=1)) <= frame["issue_utc"]).all():
            raise AssertionError(f"lag {lag} unavailable at assumed day-ahead issue time")
    return frame


def forward_folds(frame):
    """Five expanding training windows; quarterly validation 2022 Q4--2023 Q4."""
    starts = pd.date_range("2022-10-01", "2023-10-01", freq="QS")
    for k, start in enumerate(starts, 1):
        end = start + pd.DateOffset(months=3)
        boundary = start.tz_localize(TZ).tz_convert("UTC")
        train = frame["year"].ge(2019) & (frame.index <= boundary - pd.Timedelta(hours=48))
        valid = frame["date"].ge(start) & frame["date"].lt(end)
        yield k, train, valid


def model_pipeline(lags, kind="ols", alpha=1.0):
    num_cols = ["holiday"] + [f"lag_{lag}" for lag in lags]
    preprocess = ColumnTransformer([
        ("calendar", OneHotEncoder(categories=[list(range(24)),list(range(7)),list(range(1,13))],
                                   drop="first", handle_unknown="error", sparse_output=False), CAT_COLS),
        ("numeric", StandardScaler(), num_cols),
    ])
    if kind == "ols":
        model = LinearRegression()
    elif kind == "ridge":
        model = Ridge(alpha=alpha)
    elif kind == "lasso":
        model = Lasso(alpha=alpha, max_iter=50000, tol=1e-6)
    else:
        raise ValueError(kind)
    return Pipeline([("preprocess", preprocess), ("model", model)])


def mape(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    if not (np.isfinite(actual).all() and (actual > 0).all() and np.isfinite(predicted).all()):
        raise ValueError("MAPE requires finite predictions and finite positive actuals")
    return float(100 * np.mean(np.abs(actual - predicted) / actual))


def select_ols(frame):
    support = frame[["demand"] + [f"lag_{x}" for x in ALL_LAGS]].notna().all(axis=1)
    records = []
    for lags in LAG_GRID:
        for fold, train, valid in forward_folds(frame):
            train, valid = train & support, valid & support
            pipeline = model_pipeline(lags)
            pipeline.fit(frame.loc[train], frame.loc[train, "demand"])
            pred = pipeline.predict(frame.loc[valid])
            records.append({"lags": ",".join(map(str,lags)), "fold": fold,
                "train_n": int(train.sum()), "valid_n": int(valid.sum()),
                "train_last_end_utc": str(frame.index[train].max()),
                "valid_first_end_utc": str(frame.index[valid].min()),
                "valid_last_end_utc": str(frame.index[valid].max()),
                "mape_percent": mape(frame.loc[valid,"demand"],pred)})
    scores = pd.DataFrame(records)
    means = scores.groupby("lags",sort=False).apply(
        lambda g: np.average(g["mape_percent"],weights=g["valid_n"]),include_groups=False)
    chosen = tuple(map(int,means.idxmin().split(",")))
    return chosen, scores, means


def moving_day_bootstrap(predictions, methods, block_days=7, repetitions=5000, seed=SEED):
    """Paired non-circular moving blocks of complete local calendar days.

    All methods share rows and resampled days. Daily sums/counts preserve hourly
    weighting with missing values and 23/25-hour DST days. Intervals condition on
    fitted models; they do not capture refitting or across-year uncertainty.
    """
    p = predictions.copy()
    actual = p["actual"].to_numpy()
    values = np.column_stack([p[m].to_numpy() for m in methods])
    ae = np.abs(values-actual[:,None])
    ape = 100 * ae/actual[:,None]
    dates = pd.to_datetime(p["date"])
    days = pd.date_range(dates.min(),dates.max(),freq="D")
    day_ap = pd.DataFrame(ape,index=dates).groupby(level=0).sum().reindex(days,fill_value=0).to_numpy()
    day_ae = pd.DataFrame(ae,index=dates).groupby(level=0).sum().reindex(days,fill_value=0).to_numpy()
    counts = pd.Series(1,index=dates).groupby(level=0).sum().reindex(days,fill_value=0).to_numpy()
    n = len(days)
    if n < block_days:
        raise ValueError("Fewer days than bootstrap block length")
    rng = np.random.default_rng(seed)
    starts = rng.integers(0,n-block_days+1,size=(repetitions,int(np.ceil(n/block_days))))
    indexes = (starts[:,:,None]+np.arange(block_days)).reshape(repetitions,-1)[:,:n]
    denominator = counts[indexes].sum(axis=1)
    boot_mape = day_ap[indexes].sum(axis=1)/denominator[:,None]
    boot_mae = day_ae[indexes].sum(axis=1)/denominator[:,None]
    pjm_index = methods.index("PJM")
    records=[]
    for j, name in enumerate(methods):
        gap = ape[:,j] - ape[:,pjm_index]
        boot_gap = boot_mape[:,j] - boot_mape[:,pjm_index]
        lo,hi=np.quantile(boot_mape[:,j],[.025,.975])
        glo,ghi=np.quantile(boot_gap,[.025,.975])
        alo,ahi=np.quantile(boot_mae[:,j],[.025,.975])
        records.append({"method":name,"n":len(p),"mape_percent":float(ape[:,j].mean()),
            "mape_ci_low":float(lo),"mape_ci_high":float(hi),
            "mae_mw":float(ae[:,j].mean()),"mae_ci_low":float(alo),"mae_ci_high":float(ahi),
            "gap_to_pjm_pp":float(gap.mean()),"gap_ci_low":float(glo),"gap_ci_high":float(ghi),
            "bootstrap_block_days":block_days,"bootstrap_repetitions":repetitions,"seed":seed})
    return pd.DataFrame(records)
