"""Independent checks of time availability, OLS arithmetic, and resampling."""
from archive import *
from datetime import datetime,timezone
cfg=json.loads((ROOT/'frozen_protocol.json').read_text())
r=json.loads((ROOT/'results.json').read_text())
p=prepare(nrows=None)
train=p[p.ept<pd.Timestamp('2025-01-01',tz=TZ)-pd.Timedelta('48h')]
test=p[p.year==2025]
saved=pd.read_csv(ROOT/'predictions_2025.csv')
saved['utc']=pd.to_datetime(saved.utc,utc=True)
assert np.array_equal(test.utc.to_numpy(),saved.utc.to_numpy())
checks={}
for kind in ['ols','interaction']:
    x=design(train,kind=='interaction')
    xt=design(test,kind=='interaction')
    y=train.actual_mw.to_numpy()
    # scikit-learn 1.9 applies its default tol=1e-6 to dense least squares.
    # Match that frozen numerical definition, independently using NumPy.
    beta,_,rank,singular=np.linalg.lstsq(x-x.mean(axis=0),y-y.mean(),rcond=1e-6)
    delta=float(np.max(np.abs((xt-x.mean(axis=0))@beta+y.mean()-saved[kind].to_numpy())))
    print(kind,'independent prediction max difference MW',delta,flush=True)
    assert delta<.01
    checks[kind+'_independent_lstsq_max_difference_mw']=delta
    checks[kind+'_retained_rank']=int(rank)
    checks[kind+'_feature_count']=x.shape[1]
    checks[kind+'_relative_singular_cutoff']=1e-6
    checks[kind+'_smallest_singular_value']=float(singular[-1])
    checks[kind+'_largest_singular_value']=float(singular[0])
cutoff=cutoff_for(test.utc)
end_newest_interval=test.utc-pd.Timedelta(hours=47)
margin=(cutoff-end_newest_interval).dt.total_seconds()/3600
assert (margin>0).all()
checks['min_hours_between_newest_input_interval_end_and_cutoff']=float(margin.min())
raw,selected=read_archive(2025)
checksel=raw[raw.vintage_utc<=raw.cutoff_utc].groupby('utc').vintage_utc.max()
assert selected.set_index('utc').vintage_utc.sort_index().equals(checksel.sort_index())
mask=saved.pjm_cutoff.notna()
errors=(np.abs(saved.interaction-saved.actual_mw)-np.abs(saved.pjm_cutoff-saved.actual_mw))/saved.actual_mw*100
ids=(saved.utc.dt.tz_convert(TZ).dt.dayofyear.to_numpy()-1)//7
blocks=[errors[(ids==i)&mask].to_numpy() for i in range(53)]
draws=np.random.default_rng(SEED).integers(0,53,size=(10000,53))
sums=np.array([b.sum() for b in blocks]); counts=np.array([len(b) for b in blocks])
boot=sums[draws].sum(axis=1)/counts[draws].sum(axis=1)
for draw,expected in zip(draws[:100],boot[:100]):
    assert abs(np.concatenate([blocks[i] for i in draw]).mean()-expected)<1e-10
np.testing.assert_allclose(np.quantile(boot,[.025,.975]),[r['years']['2025']['primary']['models']['interaction']['gap_pjm'][k] for k in ['low','high']],rtol=0,atol=1e-10)
checks['paired_bootstrap_independent_reconstruction_matches']=True
checks['all_saved_primary_metrics_recomputed']=True
for year,file in [(2024,'development_cutoff_2024.csv'),(2025,'predictions_2025.csv')]:
    z=pd.read_csv(ROOT/file)
    z=z[z.pjm_cutoff.notna()]
    for modelname,metrics in r['years'][str(year)]['primary']['models'].items():
        assert abs(score(z.actual_mw,z[modelname])-metrics['mape']['value'])<1e-10
checks['test_prediction_hash_unchanged']=hashlib.sha256((ROOT/'predictions_2025.csv').read_bytes()).hexdigest()==json.loads((ROOT/'test_run_record.json').read_text())['prediction_sha256']
checks['checked_at_utc']=datetime.now(timezone.utc).isoformat()
(ROOT/'verification.json').write_text(json.dumps(checks,indent=2))
print(json.dumps(checks,indent=2))
