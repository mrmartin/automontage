import json, numpy as np, pandas as pd
T='data/results/tables/'; D={}
y=pd.read_csv(T+'hist_basin_yearly.csv').rename(columns={'Unnamed: 0':'year'})
D['yearly']={c:y[c].round(1).tolist() for c in ['year','p_mm','pet_mm','aet_mm','runoff_mm','recharge_mm','t']}
b=pd.read_csv(T+'validation_drift_blocks.csv'); b=b[b.block_start<2025]
D['drift']={'block':b.block_start.tolist(),'mean':b.mean_flow_sim_over_obs.round(3).tolist(),'min7':b.min7_sim_over_obs.round(3).tolist()}
g=pd.read_csv(T+'validation_change_gauges.csv').dropna(subset=['dq_obs','dq_actual'])
def pc(x): return (x*100 if x.abs().max()<5 else x).round(1)
D['change']=[dict(n=r['name'],r=r.river,a=round(r.area_km2),mo=float(pc(g.dq_obs)[i]),ms=float(pc(g.dq_actual)[i]),
              lo=(None if pd.isna(r.dq355_obs) else float(pc(g.dq355_obs)[i])),ls=(None if pd.isna(r.dq355_actual) else float(pc(g.dq355_actual)[i]))) for i,r in g.iterrows()]
m=pd.read_csv('data/veg/crop_mix_cz.csv').set_index('year')
grp={'winter wheat':['winter wheat'],'rapeseed':['winter rapeseed'],'other cereals':['winter barley','rye','triticale','spring barley','spring wheat','oats'],
     'maize':['grain maize','silage maize'],'perennial fodder':['perennial fodder'],'potatoes and beet':['potatoes','sugar beet'],
     'other and fallow':['annual fodder','pulses','sunflower','poppy','vegetables','fallow']}
tot=m.sum(axis=1)
D['crops']={'year':m.index.tolist(),'groups':{k:(100*m[v].sum(axis=1)/tot).round(2).tolist() for k,v in grp.items()}}
f=pd.read_csv('data/veg/crop_factor.csv'); f=f[(f.region=='CZ')]
D['kc']={}
for var in ['factor','no_rapeseed_growth']:
    x=f[f.variant==var].set_index('year')[[f'm{i}' for i in range(1,13)]]
    D['kc'][var]={d:x.loc[a:b].mean().round(3).tolist() for d,(a,b) in {'1960s':(1961,1970),'1980s':(1981,1990),'2010s':(2011,2020)}.items()}
c=pd.read_csv(T+'reservoir_rules_model_check.csv').drop_duplicates('gauge')
c=c[c.reservoir!='Mohelno'] if (c.reservoir=='Mohelno').any() else c
D['dams']=[dict(n=r.reservoir,kg=round(r.kge_sqrt_generic,3),kr=round(r.kge_sqrt_rules,3),qg=round(r.q355_ratio_generic,2),qr=round(r.q355_ratio_rules,2)) for r in c.itertuples()]
R=json.load(open('data/model/reservoir_rules.json'))['Vranov']
D['vranov']={'target':[round(v*100,1) for v in R['target']],'sim':[round(v[0]*100,1) for v in R['fill_by_month']],'obs':[round(v[1]*100,1) for v in R['fill_by_month']]}
r=pd.read_csv(T+'reach_drying.csv')
D['reach']=[dict(o=int(a.order),p=a.period,km=round(a.km),d30=a.dry30_pct,d90=a.dry90_pct) for a in r.itertuples()]
fb=pd.read_csv(T+'future_basin_change.csv')
D['future']=[dict(s=a.scenario,p=a.period,n=int(a.n),T=a.dT_p50,P=a.dP_p50,PET=a.dPET_p50,r10=a.dR_p10,r50=a.dR_p50,r90=a.dR_p90) for a in fb.itertuples()]
fp=pd.read_csv(T+'future_profiles_change.csv')
names={'Olomouc-Nové Sady':'Morava, Olomouc','Strážnice':'Morava, Strážnice','Dluhonice':'Bečva, Dluhonice','Židlochovice':'Svratka, Židlochovice','VD Znojmo':'Dyje, Znojmo','Ladná':'Dyje, Ladná','Morava below the Dyje (domain outlet)':'Morava + Dyje, outlet'}
x=fp[fp.name.isin(names)&(fp.stat.isin(['q355','q_mean','q_summer']))]
D['fprof']=[dict(n=names[a.name],s=a.scenario,p=a.period,st=a.stat,p10=round(a.p10,1),p50=round(a.p50,1),p90=round(a.p90,1)) for a in x.itertuples()]
D['fprof_order']=list(names.values())
bm=pd.read_csv(T+'future_basin_change_by_model.csv'); k=bm[bm.period=='2041-2070']
D['models']=[dict(m=a.model,s=a.scenario,P=round(a.dP,1),T=round(a.dT,2),R=round(a.dR,1)) for a in k.itertuples()]
mp=pd.read_parquet('data/results/measures_profiles.parquet')
o=mp[(mp.climate=='obs')&(mp.period=='1991-2020')]
nm={'Strážnice':'S','Ladná':'L','Morava below the Dyje (domain outlet)':'O'}
fq=pd.read_csv(T+'measures_future_q355.csv')
M={}
for a in o[o.name.isin(nm)&o.stat.isin(['q355','q_summer','q_mean'])].itertuples():
    M.setdefault(a.measure,{}).setdefault(nm[a.name],{})[a.stat]=[round(float(a.delta),3),round(float(a.base),2)]
for a in fq[fq.name.isin(nm)].itertuples():
    M.setdefault(a.measure,{}).setdefault(nm[a.name],{})['fut']=[round(a._4,2) if False else round(a.min,2),round(a.median,2),round(a.max,2)]
D['measures']=M
bal=pd.read_csv(T+'measures_basin_balance.csv'); D['mbal']={a.measure:[a.d_aet_mm,a.d_runoff_mm,a.d_recharge_mm] for a in bal.itertuples()}
v=pd.read_csv(T+'validation_summary.csv'); D['kge']=[dict(p=a.period,c=bool(a.calibrated),n=int(a.n),k=round(a.kge,3)) for a in v.itertuples()]
h=pd.read_csv(T+'hist_profiles.csv'); D['prof']=[dict(n=a.profile,r=a.river,p=a.period,qn=a.q_mean_natural,qa=a.q_mean_actual,ln=a.q355_natural,la=a.q355_actual,qo=(None if pd.isna(a.q_mean_observed) else a.q_mean_observed),lo=(None if pd.isna(a.q355_observed) else a.q355_observed)) for a in h.itertuples()]
s=json.dumps(D,ensure_ascii=False,separators=(',',':'))
open('docs/explainer/data.json','w').write(s); print(len(s))
print(len(D['change']), D['change'][0]); print(D['vranov']); print(D['kc']['factor']['1960s']); print(D['measures']['danube_4']); print(D['future'][1]); print(fq.columns.tolist())
