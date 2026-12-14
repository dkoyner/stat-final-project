"""One frozen 2025 fit/score, followed by prespecified paired inference.

Existing predictions are reused; rerunning summaries never refits or retunes.
"""
from archive import *
from datetime import datetime,timezone

MODELS=['week','ols','interaction','ridge','lasso','forest','pjm_cutoff']

def bootstrap_summary(p, mask=None, block_days=7):
    if mask is None: mask=np.ones(len(p),bool)
    mask=np.asarray(mask)&p.pjm_cutoff.notna().to_numpy()
    local=p.utc.dt.tz_convert(TZ)
    ids=(local.dt.dayofyear.to_numpy()-1)//block_days
    k=int(ids.max()+1)
    draws=np.random.default_rng(SEED).integers(0,k,size=(10000,k))
    weights=np.zeros((10000,k),dtype=int)
    np.add.at(weights,(np.arange(10000)[:,None],draws),1)
    count=np.bincount(ids[mask],minlength=k)
    denom=weights@count
    y=p.actual_mw.to_numpy()
    ae=np.column_stack([np.abs(p[m].to_numpy()-y) for m in MODELS])
    err=ae/y[:,None]*100
    def stats(values):
        sums=np.column_stack([np.bincount(ids[mask],weights=v[mask],minlength=k) for v in values.T])
        reps=(weights[denom>0]@sums)/denom[denom>0,None]
        means=values[mask].mean(axis=0)
        low,high=np.quantile(reps,[.025,.975],axis=0)
        return [dict(value=float(v),low=float(l),high=float(h)) for v,l,h in zip(means,low,high)]
    metrics={name:stats(arr) for name,arr in [('mape',err),('mae',ae),('gap_pjm',err-err[:,-1,None]),('gap_ols',err-err[:,1,None])]}
    return {'n':int(mask.sum()),'blocks_with_observations':int((count>0).sum()),'valid_bootstrap_draws':int((denom>0).sum()),'models':{m:{key:val[j] for key,val in metrics.items()} for j,m in enumerate(MODELS)}}

def paired_timing(p):
    # Use the original panel benchmark, including its documented EIA fallback;
    # primary cutoff sample is fully PJM-sourced and receives no fallback.
    q=p.copy()
    q['interaction']=q.pjm_cutoff
    q['pjm_cutoff']=q.pjm_forecast_mw
    valid=p.pjm_cutoff.notna()&p.pjm_forecast_mw.notna()
    return bootstrap_summary(q,valid)['models']['interaction']['gap_pjm']

def score_test(cfg):
    path=ROOT/'predictions_2025.csv'
    if path.exists():
        print('Reusing saved 2025 predictions; no new fitting.',flush=True)
        return pd.read_csv(path,parse_dates=['utc'])
    assert (ROOT/'latest_main_reconciliation.json').exists()
    assert hashlib.sha256(PANEL.read_bytes()).hexdigest()==cfg['input_sha256'][PANEL.name]
    assert cfg['no_retuning_after_test']
    p=prepare(nrows=None)
    assert p.year.max()==2025
    train=p[p.ept<pd.Timestamp('2025-01-01',tz=TZ)-pd.Timedelta('48h')]
    test=p[p.year==2025].copy()
    assert len(train)==cfg['final_training_n'] and len(test)==8760
    # Confirm the supplied panel's test outcomes match the new main's raw data.
    metered=pd.read_csv(REPO/'dataminer_baseline/raw_pjm_split/hrl_load_metered_allzones_2025.csv.gz')
    metered=metered[metered.zone.eq('RTO')].copy()
    metered['utc']=pd.to_datetime(metered.datetime_beginning_utc,format='ISO8601',utc=True)
    z=test[['utc','actual_mw']].merge(metered[['utc','mw']],on='utc',validate='one_to_one')
    assert len(z)==8760 and np.allclose(z.actual_mw,z.mw,rtol=0,atol=1e-6)
    out=test[['utc','actual_mw','pjm_forecast_mw','hour','wday','month','date','holiday']].copy()
    out['week']=test.lag168.to_numpy()
    for kind,params in cfg['model_settings'].items():
        fit=model(kind,params).fit(design(train,kind=='interaction'),train.actual_mw.to_numpy())
        out[kind]=fit.predict(design(test,kind=='interaction'))
        print('Fitted frozen model',kind,params,flush=True)
    raw,out=merge_archive(out,2025)
    assert all(np.isfinite(out[m]).all() for m in MODELS[:-1])
    out.to_csv(path,index=False)
    record={'scored_at_utc':datetime.now(timezone.utc).isoformat(),'frozen_protocol_sha256':hashlib.sha256((ROOT/'frozen_protocol.json').read_bytes()).hexdigest(),
     'training_n':len(train),'test_n':len(test),'rto_forecast_vintages':len(raw),'test_actuals_match_latest_raw':True,
     'prediction_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (ROOT/'test_run_record.json').write_text(json.dumps(record,indent=2))
    return out

def main():
    cfg=json.loads((ROOT/'frozen_protocol.json').read_text())
    years={2024:pd.read_csv(ROOT/'development_cutoff_2024.csv'),2025:score_test(cfg)}
    result={'protocol':cfg,'years':{}}
    for year,p in years.items():
        p['utc']=pd.to_datetime(p.utc,utc=True)
        p['date']=p.utc.dt.tz_convert(TZ).dt.date
        high=p.actual_mw>=cfg['diagnostics']['high_load_threshold_mw']
        holiday=p.holiday.eq(1)&p.pjm_cutoff.notna()
        y=p.loc[holiday,'actual_mw']
        coverage=p.pjm_cutoff.notna()
        info={'primary':bootstrap_summary(p),'high_load':bootstrap_summary(p,high),
         'remaining_load':bootstrap_summary(p,~high),
         'timing_difference_cutoff_minus_legacy':paired_timing(p),
         'block_sensitivity':{str(b):bootstrap_summary(p,block_days=b) for b in [14,28]},
         'month':{str(m):bootstrap_summary(p,p.month.eq(m)) for m in range(1,13)},
         'hour':{str(h):bootstrap_summary(p,p.hour.eq(h)) for h in range(24)},
         'holiday':{'n_hours':int(holiday.sum()),'n_dates':int(p.loc[holiday,'date'].nunique()),'mape':{m:score(y,p.loc[holiday,m]) for m in MODELS}},
         'coverage':{'total_hours':len(p),'matched_hours':int(coverage.sum()),'share':float(coverage.mean()),
           'by_hour':coverage.groupby(p.hour).mean().to_dict(),'missing_dates':p.loc[~coverage,'date'].astype(str).value_counts().sort_index().to_dict(),
           'min_lead_hours':float(p.lead_hours.min()),'max_lead_hours':float(p.lead_hours.max())},
         'all_hour_course_mape':{m:score(p.actual_mw,p[m]) for m in MODELS[:-1]}}
        result['years'][str(year)]=info
        print('YEAR',year,'n',info['primary']['n'],flush=True)
        for m in MODELS: print(m,info['primary']['models'][m]['mape'],info['primary']['models'][m]['gap_pjm'],flush=True)
    (ROOT/'results.json').write_text(json.dumps(result,indent=2))
    print('FINAL ANALYSIS COMPLETE',flush=True)

if __name__=='__main__': main()
