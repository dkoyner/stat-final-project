"""Select the last RTO archive evaluation at/before prior-day 13:30 Eastern."""
from development import *

def cutoff_for(utc):
    local = utc.dt.tz_convert(TZ).dt.tz_localize(None)
    return (local.dt.normalize()-pd.Timedelta(days=1)+pd.Timedelta(hours=13,minutes=30)).dt.tz_localize(TZ).dt.tz_convert('UTC')

def read_archive(year):
    raw=pd.read_csv(REPO/f'dataminer_baseline/raw_pjm_split/load_frcstd_hist_allareas_{year}.csv.gz')
    raw=raw[raw.forecast_area.eq('RTO')].copy()
    for source,target in [('evaluated_at_utc','vintage_utc'),('forecast_hour_beginning_utc','utc')]:
        raw[target]=pd.to_datetime(raw[source],format='ISO8601',utc=True)
    assert (raw.utc.dt.tz_convert(TZ).dt.year==year).all()
    assert (raw.forecast_load_mw>0).all()
    assert not raw.duplicated(['utc','vintage_utc']).any()
    raw['cutoff_utc']=cutoff_for(raw.utc)
    eligible=raw[raw.vintage_utc<=raw.cutoff_utc].sort_values(['utc','vintage_utc'])
    selected=eligible.drop_duplicates('utc',keep='last')[['utc','vintage_utc','cutoff_utc','forecast_load_mw']]
    selected=selected.rename(columns={'forecast_load_mw':'pjm_cutoff'})
    selected['lead_hours']=(selected.utc-selected.vintage_utc).dt.total_seconds()/3600
    assert (selected.vintage_utc<=selected.cutoff_utc).all()
    return raw, selected

def merge_archive(pred, year):
    raw,selected=read_archive(year)
    pred=pred.copy()
    pred['utc']=pd.to_datetime(pred.utc,utc=True)
    out=pred.merge(selected,on='utc',how='left',validate='one_to_one')
    return raw,out

if __name__=='__main__':
    raw,p=merge_archive(pd.read_csv(ROOT/'predictions_2024.csv'),2024)
    p.to_csv(ROOT/'development_cutoff_2024.csv',index=False)
    m=p.pjm_cutoff.notna()
    checks={'archive_rows':len(raw),'primary_hours':int(m.sum()),'all_hours':len(p),'coverage':float(m.mean()),
      'pjm_cutoff_mape':score(p.loc[m,'actual_mw'],p.loc[m,'pjm_cutoff']),
      'pjm_nearest24_mape_same_hours':score(p.loc[m,'actual_mw'],p.loc[m,'pjm_forecast_mw']),
      'interaction_mape':score(p.loc[m,'actual_mw'],p.loc[m,'interaction']),
      'coverage_by_hour':m.groupby(p.hour).mean().to_dict(),
      'min_lead_hours':float(p.lead_hours.min()),'max_lead_hours':float(p.lead_hours.max())}
    (ROOT/'cutoff_validation.json').write_text(json.dumps(checks,indent=2))
    print(json.dumps(checks,indent=2))
