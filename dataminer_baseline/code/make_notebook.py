"""Builds code/pjm_baseline.ipynb from code/01_baseline.py (same code, split into cells)."""
import nbformat as nbf, re
src = open("code/01_baseline.py").read()
body = src.split('"""', 2)[2].lstrip("\n")
parts = re.split(r"\n(?=# ---------- )", body)
imports, rest = parts[0], parts[1:]
load = '''import os
PANEL = next(f for f in ["panel/pjm_hourly_panel_2019_2025.csv", "pjm_hourly_panel_2019_2025.csv",
                         "/content/pjm_hourly_panel_2019_2025.csv"] if os.path.exists(f))
os.makedirs("code", exist_ok=True)
'''
md = lambda t: nbf.v4.new_markdown_cell(t)
code = lambda t: nbf.v4.new_code_cell(t.strip("\n"))
cells = [md("# How close can course methods get to PJM's next-day demand forecast?\n"
            "**STAT 4020 baseline checkpoint — group coolmathkids (Dwight, Reider)**\n\n"
            "Predict each hour of PJM system demand one day ahead from calendar terms and demand at least 48 hours old "
            "(no weather inputs), and compare with PJM's own day-ahead forecast.\n\n"
            "- Lag set chosen by five forward (expanding-window) folds inside 2019–2023, refit on 2019–2023, scored on 2024. **The 2025 test year is dropped on load and never scored here.**\n"
            "- Data: PJM Data Miner 2 hourly panel (`pjm_hourly_panel_2019_2025.csv`). To re-run in Colab, upload that file to the session's Files pane first.\n"
            "- Intervals: paired weekly block bootstrap (53 weeks of 2024, 10,000 resamples, seed 4020)."),
         code(imports), code(load)]
titles = {"load": "## 1. Load, lags on the UTC axis, calendar features",
          "cv": "## 2. Forward cross-validation picks the lag set; refit and predict 2024",
          "weekly": "## 3. Weekly block bootstrap, paired across methods",
          "figure": "## 4. Figure: overall error and error by hour of day, 2024"}
for part in rest:
    key = next(k for k in titles if part.startswith(f"# ---------- {k}"))
    part = part.replace('pd.read_csv("panel/pjm_hourly_panel_2019_2025.csv")', "pd.read_csv(PANEL)")
    if key == "weekly":
        a, b = part.split("json.dump(res", 1)
        cells += [md(titles[key]), code(a),
                  md("### Results on 2024 (MAPE %, 95% interval, gap to PJM)"),
                  code('''summary = pd.DataFrame({methods[k]: {
    "MAPE %": r["mape"], "CI low": r["mape_ci_week"][0], "CI high": r["mape_ci_week"][1],
    "MAE MW": r["mae_mw"], "Gap to PJM (pts)": r.get("gap_to_pjm", np.nan),
    "Gap CI low": r.get("gap_ci_week", [np.nan]*2)[0], "Gap CI high": r.get("gap_ci_week", [np.nan]*2)[1],
    "SE weekly blocks": r["se_week"], "SE naive (iid hours)": r["se_iid_hours"], "APE lag-1 autocorr": r["ape_acf1"]}
    for k, r in res["methods"].items()}).T.round(2)
print("Regression minus last-week: %.2f pts, 95%% CI %.2f to %.2f" % (res["ols_minus_week_gap"], *res["ols_minus_week_ci"]))
print("Train MAPE (regression): %.2f%%   Hours excluded in sensitivity: %d -> %s" % (
    res["train_mape_ols"], res["sens_n_excluded"], {k: round(v, 3) for k, v in res["sens_mape"].items()}))
summary'''),
                  code('json.dump(res, open("code/baseline_results.json", "w"), indent=1)\ncv.to_csv("code/cv_folds.csv", index=False)')]
    else:
        if key == "figure":
            part = part.replace('matplotlib.use("Agg")', "").replace('"font.family": "Helvetica Neue", ', "") + "\nplt.show()"
        cells += [md(titles[key]), code(part)]
cells[1].source = cells[1].source.replace('matplotlib.use("Agg")\n', "")
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, "code/pjm_baseline.ipynb")
