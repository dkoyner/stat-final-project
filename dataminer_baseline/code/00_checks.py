"""Independent data checks. Touches no 2025 outcomes beyond row counts."""
import pandas as pd, numpy as np
p = pd.read_csv("panel/pjm_hourly_panel_2019_2025.csv")
p["utc"] = pd.to_datetime(p["hour_beginning_utc"], utc=True)
p = p.sort_values("utc").reset_index(drop=True)
p["ept"] = p["utc"].dt.tz_convert("America/New_York")
print("rows", len(p), "unique utc", p.utc.nunique(), "gapless", (p.utc.diff().dropna()==pd.Timedelta("1h")).all())
print("ept string matches tz conversion:", (p.ept.dt.strftime("%Y-%m-%dT%H:%M:%S%z")==p.hour_beginning_ept).all())
print(p.groupby(p.ept.dt.year).size().to_dict())
d = p.groupby(p.ept.dt.date).size(); print("non-24h days:", d[d!=24].to_dict())
pre = p[p.ept.dt.year<=2024]
print("actual NaN", p.actual_mw.isna().sum(), "fcst NaN", p.pjm_forecast_mw.isna().sum())
print("actual 2019-24 min/max", pre.actual_mw.min(), pre.actual_mw.max(), "max |hourly jump|", pre.actual_mw.diff().abs().max())
print(pd.crosstab(p.ept.dt.year, p.source_forecast))
# panel vs raw metered, 2023-2024 and 2019-2022
for f in ["raw_pjm/hrl_load_metered_2019_2022.csv","raw_pjm/hrl_load_metered.csv"]:
    r = pd.read_csv(f); print(f, list(r.columns))
    zc = [c for c in r.columns if c in("zone","load_area")]
    rr = r[(r["zone"]=="RTO")] if "zone" in r else r
    print(rr[["zone","load_area"]].drop_duplicates().head(5).to_dict("records") if "load_area" in rr else "")
    rr = rr.assign(utc=pd.to_datetime(rr["datetime_beginning_utc"], utc=True))
    g = rr.groupby("utc").mw.sum().rename("raw")
    m = p.set_index("utc").join(g, how="inner"); m = m[m.ept.dt.year<=2024]
    print(" hours compared", len(m), "max abs diff MW", (m.actual_mw-m.raw).abs().max(), "dup hours in raw RTO", rr.utc.duplicated().sum())
# forecast vintage lead, 2019-2024
v = pd.to_datetime(pre.forecast_vintage_ept, errors="coerce")
vutc = v.dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
lead = (pre.utc - vutc).dt.total_seconds()/3600
print(lead.groupby(pre.ept.dt.year).describe(percentiles=[.01,.05,.5,.95,.99]).round(2))
y24 = pre.ept.dt.year==2024
print("2024 hours with lead<12h:", (lead[y24]<12).sum(), " lead<18h:", (lead[y24]<18).sum(), " missing vintage:", lead[y24].isna().sum())
print("2024 lead by local hour (median):", lead[y24].groupby(pre.ept.dt.hour[y24]).median().round(1).to_dict())
print("vintage issue hour-of-day counts 2024:", v[y24].dt.strftime("%H:%M").value_counts().head(8).to_dict())
