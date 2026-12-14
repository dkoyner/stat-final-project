"""Verify new main against the already completed development work."""
from archive import *
from datetime import datetime,timezone

raw,selected=read_archive(2024)
cols=['utc','vintage_utc','forecast_load_mw']
public=pd.read_csv(ROOT/'forecast_vintages_2024.csv')
public['utc']=pd.to_datetime(public.forecast_hour_beginning_utc,format='%m/%d/%Y %I:%M:%S %p',utc=True)
public['vintage_utc']=pd.to_datetime(public.evaluated_at_utc,format='%m/%d/%Y %I:%M:%S %p',utc=True)
pd.testing.assert_frame_equal(raw[cols].sort_values(cols[:2]).reset_index(drop=True),public[cols].sort_values(cols[:2]).reset_index(drop=True),check_dtype=False)
rawdir=REPO/'dataminer_baseline/raw_pjm_split'
manifest=pd.read_csv(rawdir/'MANIFEST.csv')
for row in manifest.itertuples():
    assert hashlib.sha256((rawdir/row.file).read_bytes()).hexdigest()==row.sha256_gz
panel=prepare()
rawload=[]
for name in ['hrl_load_metered_RTOonly_2019_2022.csv.gz','hrl_load_metered_allzones_2023.csv.gz','hrl_load_metered_allzones_2024.csv.gz']:
    x=pd.read_csv(rawdir/name)
    rawload.append(x[x.zone.eq('RTO')])
x=pd.concat(rawload)
x['utc']=pd.to_datetime(x.datetime_beginning_utc,format='ISO8601',utc=True)
assert x.utc.is_unique
joined=panel[['utc','actual_mw']].merge(x[['utc','mw']],on='utc',validate='one_to_one')
assert len(joined)==len(panel)
assert np.allclose(joined.actual_mw,joined.mw,rtol=0,atol=1e-6)
report={'checked_at_utc':datetime.now(timezone.utc).isoformat(),
 'all_manifest_hashes_verified':True,'all_65389_2024_rto_vintages_equal_public_export':True,
 'development_actuals_match_latest_raw_files':True,'development_rows_compared':len(joined),
 'protocol_changed':False,'note':'Latest main adds raw data only; same panel and all model/benchmark choices retained. Development/archive changes only make input paths portable and read the repository ISO timestamps.',
 'pretest_code_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [ROOT/'development.py',ROOT/'archive.py']}}
(ROOT/'latest_main_reconciliation.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
