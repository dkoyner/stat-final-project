"""Baseline checkpoint: PJM next-day demand, scored on 2024 (validation year).

Run from the package root:  .venv/bin/python code/01_baseline.py
2025 (test year) is dropped on load and never scored here.
"""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pandas.tseries.holiday import USFederalHolidayCalendar
from sklearn.linear_model import LinearRegression

SEED, B = 4020, 10_000
TZ = "America/New_York"
EMBARGO = pd.Timedelta("48h")
LAG_GRID = {"48": [48], "48+168": [48, 168], "48+72+168": [48, 72, 168]}

# ---------- load; all lags on the gapless UTC axis ----------
p = pd.read_csv("panel/pjm_hourly_panel_2019_2025.csv")
p["utc"] = pd.to_datetime(p["hour_beginning_utc"], utc=True)
p = p.sort_values("utc").reset_index(drop=True)
assert (p.utc.diff().dropna() == pd.Timedelta("1h")).all()
p["ept"] = p.utc.dt.tz_convert(TZ)
p["year"] = p.ept.dt.year
p = p[p.year <= 2024].copy()                      # test year never enters memory past here
for L in (48, 72, 168):
    p[f"lag{L}"] = p.actual_mw.shift(L)           # exactly L hours older, DST-proof
    assert ((p.utc - p.utc.shift(L)).dropna() == pd.Timedelta(hours=L)).all()

p["hour"] = p.ept.dt.hour
p["wday"] = p.ept.dt.day_of_week
p["month"] = p.ept.dt.month
p["date"] = p.ept.dt.date
hol = USFederalHolidayCalendar().holidays("2019-01-01", "2024-12-31")
p["holiday"] = pd.to_datetime(p.date).isin(hol).astype(int)

n_before = len(p)
m = p.dropna(subset=["lag168"]).copy()            # first 168 h of 2019 have no one-week lag
CAL = pd.get_dummies(m[["hour", "wday", "month"]].astype("category"), drop_first=True, dtype=float)
CAL["holiday"] = m.holiday.values

def design(rows, lags):
    X = CAL.loc[rows.index].copy()
    for L in lags:
        X[f"lag{L}"] = rows[f"lag{L}"].values
    return X

def mape(pred, actual):
    return float((np.abs(pred - actual) / actual).mean() * 100)

# ---------- cv: forward (expanding-window) folds inside 2019-2023 pick the lag set ----------
local = lambda s: pd.Timestamp(s, tz=TZ)
fold_starts = ["2022-10-01", "2023-01-01", "2023-04-01", "2023-07-01", "2023-10-01", "2024-01-01"]
cv_rows = []
pooled = {k: [] for k in LAG_GRID}
for i in range(5):
    v0, v1 = local(fold_starts[i]), local(fold_starts[i + 1])
    tr = m[m.ept < v0 - EMBARGO]                  # only hours fully observed 48 h before the fold
    va = m[(m.ept >= v0) & (m.ept < v1)]
    for k, lags in LAG_GRID.items():
        fit = LinearRegression().fit(design(tr, lags), tr.actual_mw)
        ape = np.abs(fit.predict(design(va, lags)) - va.actual_mw) / va.actual_mw * 100
        pooled[k].append(ape.values)
        cv_rows.append({"fold": i + 1, "validate": f"{fold_starts[i]} to {fold_starts[i+1]}", "n_train": len(tr),
                        "n_validate": len(va), "lags": k, "mape": float(ape.mean())})
cv = pd.DataFrame(cv_rows)
cv_pooled = {k: float(np.concatenate(v).mean()) for k, v in pooled.items()}
BEST = min(cv_pooled, key=cv_pooled.get)
print("CV pooled MAPE by lag set:", {k: round(v, 3) for k, v in cv_pooled.items()}, "-> chosen:", BEST)
print(cv.pivot(index="validate", columns="lags", values="mape").round(2))

# refit the chosen model once on 2019-2023; weights stay fixed through 2024
train = m[m.ept < local("2024-01-01") - EMBARGO]
val = m[m.year == 2024].copy()
ols = LinearRegression().fit(design(train, LAG_GRID[BEST]), train.actual_mw)
val["pred_ols"] = ols.predict(design(val, LAG_GRID[BEST]))
val["pred_week"] = val.lag168
val["pred_pjm"] = val.pjm_forecast_mw
val2024_by_lagset = {k: mape(LinearRegression().fit(design(train, l), train.actual_mw).predict(design(val, l)), val.actual_mw)
                     for k, l in LAG_GRID.items()}

methods = {"pjm": "PJM day-ahead forecast", "week": "Same hour last week", "ols": "Linear regression"}
for k in methods:
    val[f"e_{k}"] = val[f"pred_{k}"] - val.actual_mw
    val[f"ae_{k}"] = val[f"e_{k}"].abs()
    val[f"ape_{k}"] = val[f"ae_{k}"] / val.actual_mw * 100

# ---------- weekly block bootstrap, paired across methods ----------
day0 = pd.Timestamp("2024-01-01").date()          # a Monday: blocks are Mon-Sun local weeks
val["day_id"] = [(d - day0).days for d in val.date]
cols = [f"ape_{k}" for k in methods]

def block_boot(days, seed=SEED):
    g = val.groupby(val.day_id // days)
    S = g[cols].sum().values                      # per-block sums of APE, all methods kept together
    N = g.size().values.astype(float)
    idx = np.random.default_rng(seed).integers(0, len(N), size=(B, len(N)))
    return S[idx].sum(axis=1) / N[idx].sum(axis=1)[:, None]   # B x methods MAPE

bw = block_boot(7)
ci = lambda a: [float(x) for x in np.percentile(a, [2.5, 97.5])]

res = {"n_panel_2019_2024": n_before, "n_dropped_lag": n_before - len(m), "n_train": len(train),
       "n_val": len(val), "n_coef": int(design(train, LAG_GRID[BEST]).shape[1]),
       "n_week_blocks": int((val.day_id // 7).nunique()), "seed": SEED, "B": B,
       "cv_pooled_mape": cv_pooled, "cv_chosen": BEST, "val2024_mape_by_lagset": val2024_by_lagset,
       "cv_folds": cv_rows, "methods": {}}
for j, k in enumerate(methods):
    r = {"mape": float(val[f"ape_{k}"].mean()), "mape_ci_week": ci(bw[:, j]),
         "mae_mw": float(val[f"ae_{k}"].mean()), "bias_mw": float(val[f"e_{k}"].mean()),
         "se_week": float(bw[:, j].std()),
         "se_iid_hours": float(val[f"ape_{k}"].std() / np.sqrt(len(val))),
         "ape_acf1": float(val[f"ape_{k}"].autocorr(1))}
    if k != "pjm":
        r["gap_to_pjm"] = r["mape"] - float(val.ape_pjm.mean())
        r["gap_ci_week"] = ci(bw[:, j] - bw[:, 0])
    res["methods"][k] = r
res["ols_minus_week_gap"] = float(val.ape_ols.mean() - val.ape_week.mean())
res["ols_minus_week_ci"] = ci(bw[:, 2] - bw[:, 1])
res["train_mape_ols"] = mape(ols.predict(design(train, LAG_GRID[BEST])), train.actual_mw)
res["block_length_sensitivity_ols_gap_ci"] = {f"{d}d": ci((lambda b: b[:, 2] - b[:, 0])(block_boot(d))) for d in (7, 14, 28)}

# sensitivity: drop hours where the PJM benchmark is EIA-filled or issued < 12 h ahead
v = pd.to_datetime(val.forecast_vintage_ept, errors="coerce")
lead = (val.utc - v.dt.tz_localize(TZ, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")).dt.total_seconds() / 3600
clean = (val.source_forecast == "pjm_load_frcstd_hist") & (lead >= 12)
res["sens_n_excluded"] = int((~clean).sum())
res["sens_mape"] = {k: float(val.loc[clean, f"ape_{k}"].mean()) for k in methods}
res["pjm_lead_h_2024"] = {"median": float(lead.median()), "p01": float(lead.quantile(.01)), "max": float(lead.max())}
res["by_month_mape"] = {k: val.groupby("month")[f"ape_{k}"].mean().round(2).to_dict() for k in methods}
by_hour = val.groupby("hour")[cols].mean()
res["by_hour_mape"] = {k: by_hour[f"ape_{k}"].round(2).to_dict() for k in methods}
json.dump(res, open("code/baseline_results.json", "w"), indent=1)
cv.to_csv("code/cv_folds.csv", index=False)
print(json.dumps({k: v for k, v in res.items() if k not in ("cv_folds", "by_month_mape", "by_hour_mape")}, indent=1))

# ---------- figure: overall MAPE with intervals, and MAPE by local hour of day, 2024 ----------
INK, MUTED, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
color = {"pjm": "#2a78d6", "week": "#eb6834", "ols": "#1baf7a"}
plt.rcParams.update({"font.family": "Helvetica Neue", "font.size": 11})
fig, (a0, a1) = plt.subplots(1, 2, figsize=(11.5, 5.2), dpi=200, facecolor=SURF, gridspec_kw={"width_ratios": [1, 1.7]})
order = ["week", "ols", "pjm"]
for i, k in enumerate(order):
    r = res["methods"][k]
    lo, hi = r["mape_ci_week"]
    a0.bar(i, r["mape"], width=0.55, color=color[k], zorder=2)
    a0.errorbar(i, r["mape"], yerr=[[r["mape"] - lo], [hi - r["mape"]]], color=INK, capsize=4, lw=1.2, zorder=3)
    a0.text(i, hi + 0.4, f"{r['mape']:.2f}%", ha="center", color=INK, fontsize=11, fontweight="bold")
a0.set_xticks(range(3)); a0.set_xticklabels(["Same hour\nlast week", "Linear\nregression", "PJM\nforecast"])
a0.set_ylabel("Mean absolute percentage error, %", color=MUTED)
a0.set_title("Whole year, with 95% weekly-block intervals", loc="left", fontsize=10.5, color=INK)
for k, name in methods.items():
    y = by_hour[f"ape_{k}"]
    a1.plot(y.index, y.values, color=color[k], lw=2, marker="o", ms=4, mec=SURF, mew=1, zorder=3)
    a1.text(23.5, y.iloc[-1], name, color=INK, va="center", fontsize=10)
a1.set_xlim(-0.5, 23.5)
a1.set_xticks(range(0, 24, 3)); a1.set_xticklabels([f"{h:02d}:00" for h in range(0, 24, 3)])
a1.set_xlabel("Hour of day (Eastern, hour beginning)", color=MUTED)
a1.set_title("By hour of day", loc="left", fontsize=10.5, color=INK)
top = 12
for ax in (a0, a1):
    ax.set_facecolor(SURF); ax.set_ylim(0, top)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID); ax.tick_params(colors=MUTED, length=0)
g = res["methods"]["ols"]
fig.suptitle(f"Without weather, linear regression misses by {g['mape']:.1f}%, about {g['mape']/res['methods']['pjm']['mape']:.0f} times PJM's own forecast error",
             x=0.02, ha="left", fontsize=13, fontweight="bold", color=INK)
fig.text(0.02, 0.895, f"Validation year 2024, all {len(val):,} hours. Trained on 2019-2023; lags {BEST.replace('+', ', ')} h chosen by five forward folds. "
         "Inputs are calendar terms and demand at least 48 hours old.", fontsize=9.5, color=MUTED)
fig.text(0.02, 0.015, "Data: PJM Data Miner 2 (metered load; forecast vintage closest to 24 h ahead). Intervals: 10,000 paired resamples of 53 calendar weeks, seed 4020. 2025 test year untouched.",
         fontsize=8, color=MUTED)
fig.subplots_adjust(left=0.07, right=0.86, top=0.80, bottom=0.14, wspace=0.16)
fig.savefig("baseline.png", facecolor=SURF)
