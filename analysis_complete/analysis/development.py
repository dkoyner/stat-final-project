"""Reconstruct the submitted models and widen grids without reading test rows."""
from pathlib import Path
import os, sys, json, hashlib, time
ROOT = Path(__file__).resolve().parent
WORKSPACE = next((p for p in ROOT.parents if (p/'tmp/ese4020/pythonlibs').is_dir()), ROOT.parents[1])
sys.path.insert(0, str(WORKSPACE / 'tmp/ese4020/pythonlibs'))
os.environ.setdefault('OMP_NUM_THREADS', '2')
import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
from sklearn.linear_model import LinearRegression, Ridge, Lasso
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
threadpool_limits(2)
REPO = Path(os.environ.get('PJM_REPO', str(ROOT.parents[1] if (ROOT.parents[1]/'dataminer_baseline').exists() else WORKSPACE/'tmp/pjm-analysis-nov30')))
PANEL = REPO/'dataminer_baseline/panel/pjm_hourly_panel_2019_2025.csv'
TZ='America/New_York'
SEED=4020
LAGS=[48,72,168]

def prepare(nrows=52608):
    p=pd.read_csv(PANEL,nrows=nrows)
    p['utc']=pd.to_datetime(p.hour_beginning_utc,utc=True)
    assert p.utc.is_unique and (p.utc.diff().dropna()==pd.Timedelta('1h')).all()
    p['ept']=p.utc.dt.tz_convert(TZ)
    for L in LAGS: p[f'lag{L}']=p.actual_mw.shift(L)
    p['hour']=p.ept.dt.hour
    p['wday']=p.ept.dt.dayofweek
    p['month']=p.ept.dt.month
    p['year']=p.ept.dt.year
    p['date']=p.ept.dt.date
    h=USFederalHolidayCalendar().holidays('2019-01-01','2025-12-31')
    p['holiday']=pd.to_datetime(p.date).isin(h).astype(float)
    return p.dropna(subset=['lag168']).copy()

def design(p,interaction=False,lags=LAGS):
    cols=[]
    for k,n in [('hour',24),('wday',7),('month',13)]:
        levels=range(1,n) if k!='month' else range(2,n)
        for v in levels: cols.append((p[k].to_numpy()==v).astype(float))
    cols.append(p.holiday.to_numpy())
    cols.extend(p[f'lag{L}'].to_numpy() for L in lags)
    if interaction:
        for h in range(1,24):
            for w in range(1,7): cols.append(((p.hour.to_numpy()==h)&(p.wday.to_numpy()==w)).astype(float))
    return np.column_stack(cols)

def model(kind,params):
    if kind in ['ols','interaction']: return LinearRegression(tol=1e-6)
    if kind=='ridge': return make_pipeline(StandardScaler(),Ridge(alpha=params['alpha']))
    if kind=='lasso': return make_pipeline(StandardScaler(),Lasso(alpha=params['alpha'],max_iter=100000,tol=1e-6))
    if kind=='forest': return RandomForestRegressor(n_estimators=120,random_state=SEED,n_jobs=8,**params)
    raise ValueError(kind)

def score(y,pred): return float(np.mean(np.abs(y-pred)/y)*100)

def main():
    p=prepare()
    assert p.year.max()==2024 and len(p)==52440
    starts=pd.to_datetime(['2022-10-01','2023-01-01','2023-04-01','2023-07-01','2023-10-01','2024-01-01']).tz_localize(TZ)
    folds=[]
    for a,b in zip(starts[:-1],starts[1:]):
        folds.append((p[p.ept<a-pd.Timedelta('48h')],p[(p.ept>=a)&(p.ept<b)]))
    candidates=[('ols',{}),('interaction',{})]
    candidates += [('ridge',{'alpha':a}) for a in [0.01,.1,1,10,100,1000,10000,100000,1000000,10000000]]
    candidates += [('lasso',{'alpha':a}) for a in [.01,.1,1,10,100,1000,10000]]
    candidates += [('forest',{'max_depth':d,'min_samples_leaf':l}) for d in [8,16,32,None] for l in [1,5,20,80]]
    records=[]
    cp=ROOT/'cv_progress.json'
    if cp.exists(): records=json.loads(cp.read_text())
    for kind,params in candidates:
        key=kind+json.dumps(params,sort_keys=True)
        if any(r['key']==key for r in records): continue
        values=[]; counts=[]
        begin=time.time()
        for train,val in folds:
            fit=model(kind,params).fit(design(train,kind=='interaction'),train.actual_mw.to_numpy())
            values.append(score(val.actual_mw.to_numpy(),fit.predict(design(val,kind=='interaction'))))
            counts.append(len(val))
        row={'key':key,'kind':kind,'params':params,'fold_mape':values,'fold_n':counts,'pooled_mape':float(np.average(values,weights=counts))}
        records.append(row)
        cp.write_text(json.dumps(records,indent=2))
        print(kind,params,'CV',round(row['pooled_mape'],6),'seconds',round(time.time()-begin,1),flush=True)
    selected={}
    train=p[p.ept<pd.Timestamp('2024-01-01',tz=TZ)-pd.Timedelta('48h')]
    val=p[p.year==2024].copy()
    pred=val[['utc','actual_mw','pjm_forecast_mw','hour','wday','month','date','holiday']].copy()
    pred['week']=val.lag168.to_numpy()
    for kind in ['ols','interaction','ridge','lasso','forest']:
        r=min((r for r in records if r['kind']==kind),key=lambda r:r['pooled_mape'])
        selected[kind]=r
        fit=model(kind,r['params']).fit(design(train,kind=='interaction'),train.actual_mw.to_numpy())
        pred[kind]=fit.predict(design(val,kind=='interaction'))
        r['development_mape']=score(val.actual_mw.to_numpy(),pred[kind].to_numpy())
    pred.to_csv(ROOT/'predictions_2024.csv',index=False)
    (ROOT/'selected_development.json').write_text(json.dumps(selected,indent=2))
    print('DEVELOPMENT COMPLETE',json.dumps(selected),flush=True)

if __name__=='__main__':main()
