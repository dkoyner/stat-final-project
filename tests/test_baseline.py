from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
import pandas as pd
import pytest
from pjm_baseline import *

@pytest.fixture(scope="module")
def raw():
    return pd.read_csv(ROOT/"data/processed/pjm_2018h2_2024.csv")

@pytest.fixture(scope="module")
def frame(raw):
    return make_features(clean_data(raw))


def test_hour_ending_midnight_and_dst(frame):
    midnight=pd.Timestamp("2025-01-01 05:00",tz="UTC")
    assert frame.loc[midnight,"date"]==pd.Timestamp("2024-12-31")
    assert frame.loc[midnight,"hour"]==23
    day_counts=frame[frame.year.eq(2024)].groupby("date").size()
    assert day_counts.loc["2024-03-10"]==23
    assert day_counts.loc["2024-11-03"]==25
    assert len(frame[frame.year.eq(2024)])==8784
    assert frame.index.is_unique


def test_flagged_replacements_are_not_targets(raw):
    clean=clean_data(raw)
    flagged=clean["Demand (MW)"].notna() & clean["Demand (MW) (Imputed)"].notna()
    assert flagged.sum()==7
    assert clean.loc[flagged,"demand"].isna().all()
    assert clean.loc[flagged,"Demand (MW) (Imputed)"].eq(clean.loc[flagged,"pjm"]).all()


def test_missing_timestamp_does_not_shift_lags(raw):
    clean=clean_data(raw)
    removed=pd.Timestamp("2024-02-01 12:00",tz="UTC")
    missing=clean.drop(index=removed)
    features=make_features(missing)
    assert np.isnan(features.loc[removed+pd.Timedelta(hours=48),"lag_48"])
    nearby=removed+pd.Timedelta(hours=49)
    assert features.loc[nearby,"lag_48"]==clean.loc[removed+pd.Timedelta(hours=1),"demand"]


def test_future_observations_cannot_change_earlier_features(raw):
    clean=clean_data(raw)
    cutoff=pd.Timestamp("2024-06-01",tz="UTC")
    changed=clean.copy()
    changed.loc[changed.index>=cutoff,"demand"]=1e12
    a,b=make_features(clean),make_features(changed)
    before=a.index<cutoff
    pd.testing.assert_frame_equal(a.loc[before,["lag_48","lag_72","lag_168","last_week"]],
                                  b.loc[before,["lag_48","lag_72","lag_168","last_week"]])


def test_no_2025_operating_data_allowed(raw):
    extra=raw.iloc[[-1]].copy()
    extra["Data Date"]="01/01/2025"
    extra["UTC Time at End of Hour"]="01/01/2025 6:00:00 AM"
    with pytest.raises(ValueError,match="Holdout lock"):
        clean_data(pd.concat([raw,extra],ignore_index=True))


def test_lags_available_before_daily_issue(frame):
    for lag in ALL_LAGS:
        age=frame.index-frame[f"source_{lag}"]
        assert (age==pd.Timedelta(hours=lag)).all()
        assert ((frame[f"source_{lag}"]+pd.Timedelta(hours=1))<=frame.issue_utc).all()
    for _,train,valid in forward_folds(frame):
        assert not (train & valid).any()
        assert frame.loc[valid,"year"].max()<=2023
        assert frame.index[train].max()+pd.Timedelta(hours=1)<frame.loc[valid,"issue_utc"].min()
        assert frame.index[train].max()<frame.index[valid].min()


def test_same_clock_weekly_baseline_across_dst(frame, raw):
    # Noon EDT after transition should map to noon EST seven local days earlier.
    target=pd.Timestamp("2024-03-12 17:00",tz="UTC")
    source=pd.Timestamp("2024-03-05 18:00",tz="UTC")
    assert frame.loc[target,"last_week"]==frame.loc[source,"demand"]
    # Two 1 a.m. intervals in the prior autumn week are averaged.
    target=pd.Timestamp("2024-11-10 07:00",tz="UTC")
    synthetic=clean_data(raw)
    synthetic.loc[pd.to_datetime(["2024-11-03 06:00Z","2024-11-03 07:00Z"]),"demand"]=[80000.0,82000.0]
    assert make_features(synthetic).loc[target,"last_week"]==81000.0
    assert np.isnan(frame.loc[target,"last_week"])  # actual source day is missing
    # The previous spring Sunday had no 2 a.m. start, so use the 168-hour fallback.
    target=pd.Timestamp("2024-03-17 07:00",tz="UTC")
    assert frame.loc[target,"weekly_clock_fallback"]
    synthetic.loc[target-pd.Timedelta(hours=168),"demand"]=83000.0
    assert make_features(synthetic).loc[target,"last_week"]==83000.0


def test_preprocessing_fitted_only_on_training(frame):
    _,train,valid=next(forward_folds(frame))
    lag_cols=[f"lag_{n}" for n in ALL_LAGS]
    train &= frame[["demand"]+lag_cols].notna().all(axis=1)
    model=model_pipeline(ALL_LAGS)
    model.fit(frame.loc[train],frame.loc[train,"demand"])
    scaler=model.named_steps["preprocess"].named_transformers_["numeric"]
    expected=frame.loc[train,["holiday"]+lag_cols].mean().to_numpy()
    np.testing.assert_allclose(scaler.mean_,expected)
    before=scaler.mean_.copy()
    extreme=frame.loc[valid].dropna(subset=lag_cols).copy()
    extreme[lag_cols]=1e12
    model.predict(extreme)
    np.testing.assert_array_equal(scaler.mean_,before)


def test_paired_bootstrap_keeps_shared_errors_and_constant_difference():
    rng=np.random.default_rng(17)
    idx=pd.date_range("2024-01-01",periods=24*35,freq="h")
    error=rng.uniform(1,5,len(idx))
    p=pd.DataFrame({"date":idx.normalize(),"actual":100.0,"PJM":100+error,"clone":100+error,"plus_two":102+error})
    result=moving_day_bootstrap(p,["PJM","clone","plus_two"],repetitions=300).set_index("method")
    assert result.loc["clone","gap_ci_low"]==0
    assert result.loc["clone","gap_ci_high"]==0
    np.testing.assert_allclose(result.loc["plus_two",["gap_ci_low","gap_ci_high"]].astype(float),[2,2],atol=1e-12)


def test_saved_metrics_and_common_hours():
    p=pd.read_csv(ROOT/"results/predictions_2024.csv")
    m=pd.read_csv(ROOT/"results/metrics_2024.csv").set_index("method")
    assert not p.isna().any().any()
    assert len(p)==8595
    assert pd.to_datetime(p.date).dt.year.eq(2024).all()
    for method in ["PJM","OLS","Last week"]:
        assert abs(mape(p.actual,p[method])-m.loc[method,"mape_percent"])<1e-7
        assert m.loc[method,"n"]==len(p)
        assert m.loc[method,"mape_ci_low"]<m.loc[method,"mape_percent"]<m.loc[method,"mape_ci_high"]
