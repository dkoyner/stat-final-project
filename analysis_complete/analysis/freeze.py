"""Record the pre-test decision rule; refuse to replace an existing freeze."""
from development import *
from datetime import datetime, timezone

if __name__=='__main__':
    target=ROOT/'frozen_protocol.json'
    if target.exists(): raise SystemExit('Protocol already frozen; do not overwrite.')
    selected=json.loads((ROOT/'selected_development.json').read_text())
    p=prepare()
    train=p[p.ept<pd.Timestamp('2025-01-01',tz=TZ)-pd.Timedelta('48h')]
    cfg={
      'frozen_at_utc':datetime.now(timezone.utc).isoformat(),
      'development_year':2024,'final_test_year':2025,
      'primary_model':'interaction','selection_basis':'Lowest pooled 2019-2023 cross-validation MAPE and lowest 2024 development MAPE; six-model 2024 selection may be optimistic.',
      'model_settings':{k:v['params'] for k,v in selected.items()},
      'final_training':'2019-01-08 local through strictly before 2024-12-30 00:00 Eastern; 48-hour boundary embargo',
      'final_training_n':len(train),'lags_utc_hours':LAGS,
      'primary_benchmark':'Latest RTO load_frcstd_hist evaluated_at_utc at or before prior local-calendar-day 13:30 America/New_York; no EIA fallback; common available-hour sample.',
      'forecast_cutoff_time':'13:30','timezone':TZ,'seed':SEED,'forest_trees':120,
      'primary_metric':'Hourly MAPE percent; paired differences in percentage points.',
      'secondary_metrics':['MAE MW','MAPE difference from additive OLS','PJM cutoff minus legacy nearest-24-hour benchmark on identical hours'],
      'bootstrap':{'draws':10000,'seed':SEED,'interval':'95 percent percentile','blocks':'Nonoverlapping 7-local-calendar-day blocks anchored January 1, retaining the last partial block; resample blocks and divide error sums by resampled hour counts; same draws for paired comparisons.', 'sensitivity_days':[14,28]},
      'diagnostics':{'high_load_threshold_mw':float(train.actual_mw.quantile(.9)),'high_load_definition':'Actual load at least the 90th percentile of final training load; threshold fixed before test.', 'by':['local month','local hour'],'holiday':'US federal observed holiday dates; descriptive point estimates only, too few independent days for reliable interval.'},
      'prior_test_exposure':'The supplied repository includes a PJM-only exploratory summary using 2025. Course-model predictions and paired 2025 comparisons are first evaluated only after this freeze; the overall dataset was not completely unseen.',
      'no_retuning_after_test':True,
      'input_sha256':{str(x.name):hashlib.sha256(x.read_bytes()).hexdigest() for x in [PANEL,ROOT/'development.py',ROOT/'archive.py',ROOT/'cv_progress.json',ROOT/'forecast_vintages_2024.csv']}
    }
    target.write_text(json.dumps(cfg,indent=2))
    print(json.dumps(cfg,indent=2))
