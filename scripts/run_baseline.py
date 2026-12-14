"""Run the locked pre-2025 baseline checkpoint and save auditable artifacts."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from pjm_baseline import *
import hashlib
import platform
import sklearn
import scipy
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    results = ROOT/"results"
    submission=ROOT/"submission"
    results.mkdir(exist_ok=True)
    submission.mkdir(exist_ok=True)
    raw=pd.read_csv(ROOT/"data/processed/pjm_2018h2_2024.csv")
    data=clean_data(raw)
    frame=make_features(data)
    lag_cols=[f"lag_{x}" for x in ALL_LAGS]
    support=frame[["demand"]+lag_cols].notna().all(axis=1)
    chosen,cv,means=select_ols(frame)
    cv.to_csv(results/"cv_folds.csv",index=False)
    means.rename("weighted_mape_percent").to_csv(results/"cv_summary.csv")
    boundary=pd.Timestamp("2024-01-01",tz=TZ).tz_convert("UTC")
    train=frame["year"].ge(2019)&frame["year"].le(2023)&(frame.index<=boundary-pd.Timedelta(hours=48))&support
    valid=frame["year"].eq(2024)&frame[["demand","pjm","last_week"]+lag_cols].notna().all(axis=1)
    model=model_pipeline(chosen)
    model.fit(frame.loc[train],frame.loc[train,"demand"])
    predictions=pd.DataFrame({"end_utc":frame.index[valid],
        "date":frame.loc[valid,"date"].dt.strftime("%Y-%m-%d").to_numpy(),
        "hour":frame.loc[valid,"hour"].to_numpy(),
        "actual":frame.loc[valid,"demand"].to_numpy(),
        "Last week":frame.loc[valid,"last_week"].to_numpy(),
        "OLS":model.predict(frame.loc[valid]),"PJM":frame.loc[valid,"pjm"].to_numpy()})
    predictions.to_csv(results/"predictions_2024.csv",index=False,float_format="%.10g")
    methods=["Last week","OLS","PJM"]
    metrics=moving_day_bootstrap(predictions,methods)
    metrics.to_csv(results/"metrics_2024.csv",index=False)
    sensitivity=pd.concat([moving_day_bootstrap(predictions,methods,block_days=b) for b in (7,14,28)],ignore_index=True)
    sensitivity.to_csv(results/"bootstrap_sensitivity.csv",index=False)
    features=model.named_steps["preprocess"].get_feature_names_out().tolist()
    pd.DataFrame({"feature":features,"coefficient":model.named_steps["model"].coef_}).to_csv(results/"ols_coefficients.csv",index=False)
    # Attribute every target exclusion; flags can overlap and are saved per hour.
    reasons=pd.DataFrame({"end_utc":frame.index,"date":frame["date"],"year":frame["year"],
        "missing_or_invalid_actual":frame["demand"].isna(),
        "missing_pjm":frame["pjm"].isna(),"missing_weekly":frame["last_week"].isna(),
        "missing_lag48":frame["lag_48"].isna(),"missing_lag72":frame["lag_72"].isna(),
        "missing_lag168":frame["lag_168"].isna(),"evaluation_included":valid})
    reasons[frame["year"].ge(2019)].to_csv(results/"row_audit.csv",index=False)
    counts=frame.groupby("year").agg(hours=("demand","size"),invalid_demand=("demand_invalid","sum"),missing_pjm=("pjm",lambda x:x.isna().sum()))
    counts.to_csv(results/"data_quality_by_year.csv")
    bad=data.loc[data["Demand (MW)"].notna() & data["Demand (MW) (Imputed)"].notna(),
        ["Demand (MW)","Demand (MW) (Imputed)","Demand Forecast (MW)"]]
    bad.to_csv(results/"source_flagged_anomalies.csv")
    daycounts=frame.groupby("date").size()
    dst=daycounts[daycounts.ne(24)]
    dst.rename("hours").to_csv(results/"dst_days.csv")
    expected=pd.date_range(data.index.min(),data.index.max(),freq="h")
    encoded_count=len(features)
    audit={"raw_loaded_rows":len(raw),"study_rows_2019_2024":int(frame["year"].ge(2019).sum()),
        "training_rows":int(train.sum()),"validation_expected_hours":int(frame["year"].eq(2024).sum()),
        "validation_scored_hours":int(valid.sum()),"validation_excluded_hours":int((frame["year"].eq(2024)&~valid).sum()),
        "missing_utc_timestamps":int(len(expected.difference(data.index))),"duplicate_utc_timestamps":0,
        "flagged_nonmissing_actuals":len(bad),"chosen_lags_hours":list(chosen),
        "input_variables":4+len(chosen),"encoded_features":encoded_count,
        "cv_folds":5,"cv_selection_mape":float(means.min()),
        "training_last_end_utc":str(frame.index[train].max()),
        "validation_first_end_utc":str(frame.index[valid].min()),
        "validation_last_end_utc":str(frame.index[valid].max()),
        "holdout_2025_downloaded":False,"holdout_2025_scored":False,
        "seed":SEED,"ols_intercept":float(model.named_steps["model"].intercept_),
        "validation_exclusions_by_reason":{c:int(reasons.loc[frame["year"].eq(2024),c].sum()) for c in reasons if c.startswith("missing")},
        "weekly_clock_fallbacks_2024":int(frame.loc[frame["year"].eq(2024),"weekly_clock_fallback"].sum()),
        "versions":{"python":platform.python_version(),"numpy":np.__version__,"pandas":pd.__version__,"scikit_learn":sklearn.__version__,"scipy":scipy.__version__,"matplotlib":matplotlib.__version__}}
    (results/"run_summary.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    # Archive exact source/config digest alongside the results.
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_text(encoding="utf-8-sig").encode("utf-8")).hexdigest() for p in [ROOT/"src/pjm_baseline.py",Path(__file__),ROOT/"data/manifest.json"]}
    (results/"run_hashes.json").write_text(json.dumps(hashes,indent=2)+"\n",encoding="utf-8")
    hourly=[]
    for name in methods:
        for hour,g in predictions.groupby("hour"):
            hourly.append({"method":name,"hour":hour,"n":len(g),"mape_percent":mape(g.actual,g[name])})
    hourly=pd.DataFrame(hourly)
    hourly.to_csv(results/"error_by_hour.csv",index=False)
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"axes.spines.top":False,"axes.spines.right":False})
    colors={"Last week":"#8996a5","OLS":"#2367a3","PJM":"#de7b2e"}
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),gridspec_kw={"width_ratios":[1,1.25]})
    for i,row in metrics.iterrows():
        axes[0].bar(i,row.mape_percent,color=colors[row.method],width=.62)
        axes[0].errorbar(i,row.mape_percent,yerr=[[row.mape_percent-row.mape_ci_low],[row.mape_ci_high-row.mape_percent]],fmt="none",ecolor="#202630",capsize=5)
        axes[0].text(i,row.mape_ci_high+.35,f"{row.mape_percent:.2f}%",ha="center",weight="bold")
    axes[0].set_xticks(range(3),methods)
    axes[0].set_ylabel("Mean absolute percentage error (%)")
    axes[0].set_title("Annual error with 95% block intervals",loc="left",fontsize=12)
    axes[0].set_ylim(0,metrics.mape_ci_high.max()+2)
    for name,g in hourly.groupby("method",sort=False):
        axes[1].plot(g.hour,g.mape_percent,label=name,color=colors[name],linewidth=2.2)
    axes[1].set_xlabel("Hour starting (America/New_York)")
    axes[1].set_ylabel("Mean absolute percentage error (%)")
    axes[1].set_xticks([0,4,8,12,16,20,23])
    axes[1].set_title("Error by local hour",loc="left",fontsize=12)
    axes[1].legend(frameon=False)
    for ax in axes:
        ax.grid(axis="y",alpha=.18)
        ax.set_axisbelow(True)
    fig.suptitle("PJM demand forecasting without weather inputs",x=.065,ha="left",fontsize=17,weight="bold")
    fig.text(.065,.895,f"2024 validation | {len(predictions):,} matched hours | 2019-2023 training; five forward CV folds",fontsize=11,color="#555b65")
    fig.text(.065,.025,"Intervals: 5,000 paired moving-block resamples of 7 local days, seed 4020.\nSource: U.S. EIA Form 930, retrieved November 9, 2026. 2025 test data remain untouched.",fontsize=9,color="#555b65")
    fig.subplots_adjust(left=.065,right=.98,top=.79,bottom=.19,wspace=.27)
    fig.savefig(submission/"baseline.png",dpi=200)
    plt.close(fig)
    print(metrics.to_string(index=False),flush=True)
    print(json.dumps(audit,indent=2),flush=True)

if __name__=="__main__":
    main()
