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
# the two goals: water held in the basin, small streams no drier than in 1961-1990
gr=pd.read_csv(T+'goals_reference.csv'); gm=pd.read_csv(T+'goals_measures.csv')
def _gref(case,per):
    a=gr[(gr.case==case)&(gr.period==per)].iloc[0]; f=a.store_total_mil_m3/a.store_total
    return dict(store=round(float(a.store_total_mil_m3),1),soil=round(float(a.store_soil*f),1),gw=round(float(a.store_groundwater*f),1),res=round(float((a.store_reservoirs+a.store_aquifers)*f),1),
                days=round(float(a['small:dry_days']),1),o1=round(float(a['o1:dry_days']),1),o2=round(float(a['o2:dry_days']),1),dry90=round(float(a['small:dry90_km'])),rech=round(float(a.recharge_mm),1),aet=round(float(a.aet_mm),1))
G=dict(ref={'h61':_gref('history','1961-1990'),'h91':_gref('history','1991-2020'),'h11':_gref('history','2011-2025'),'h15':_gref('history','2015-2019')},m={})
for st in ('median','min','max'):
    c="today's system, six climate models (%s)"%st
    if len(gr[gr.case==c]): G['ref']['f41_'+st]=_gref(c,'2041-2070'); G['ref']['f91_'+st]=_gref(c,'1991-2020')
o=gm[(gm.case=='observed climate')&(gm.period=='2011-2025')].set_index('measure')
for mname,a in o.iterrows():
    G['m'][mname]=dict(store=round(float(a.d_store_mil_m3),3),soil=round(float(a.d_store_soil_mil_m3),1),gw=round(float(a.d_store_groundwater_mil_m3),1),
                       res=round(float(a.d_store_reservoirs_mil_m3+a.d_store_aquifers_mil_m3),1),pond=round(float(a.d_store_ponds_mil_m3),1),
                       reg=round(float(a.store_regained_pct),1),days=round(float(a.d_small_dry_days),2),und=round(float(a.drying_undone_pct),1),
                       km90=round(float(a.d_small_dry90_km)),rech=round(float(a.d_recharge_mm),2),aet=round(float(a.d_aet_mm),2))
f=gm[(gm.case=='six climate models')&(gm.period=='2041-2070')]
for a in f.itertuples():
    if a.measure in G['m']:
        G['m'][a.measure].setdefault('f',{})[a.stat]=[round(float(a.d_store_mil_m3),1),round(float(a.d_small_dry_days),2),round(float(a.drying_undone_pct),1)]
D['goals']=G
# levers, surrogate and optimiser
import os
lr=pd.read_csv(T+'levers_runs.csv'); le=pd.read_csv(T+'levers_effects.csv'); lc=pd.read_csv(T+'levers_chosen.csv')
lref=pd.read_csv(T+'levers_reference.csv').set_index('item'); lfit=pd.read_csv(T+'levers_surrogate_fit.csv').set_index('output')
def _lvlab(r):
    k=r.lever
    geo={'ret_crystalline':('crystalline rock',9131),'ret_flysch':('the flysch',6187),'ret_neogene':('the Neogene basins',6606),'ret_culm':('the Culm',2168),'ret_cretaceous_perm':('Cretaceous and Permian rock',1287)}
    if k in geo: return 'Retention in %s, %d mil. m³'%(geo[k][0],round(6*geo[k][1]/1000))
    if k=='fodder': return 'Perennial fodder %d %% of arable land (today %d %%)'%(round(100*r.value),round(100*r.today))
    if k=='spring': return 'Spring cereals %d %% of arable land (today %d %%)'%(round(100*r.value),round(100*r.today))
    return {'drains':'All tile drains closed','forest_mix':'All conifer stands to broadleaved or mixed','unseal':'All runoff of sealed surfaces soaked away',
            'soil_cap':'Soil care: 20 % more water held for plants','to_grass':'30 % of arable land to grass','to_forest':'20 % of arable land to forest',
            'ponds':'Ponds and wetlands on 3 % of farmland'}[k]
LV=dict(today=dict(store=round(float(lref.loc['today (2011-2025)','store_mil_m3']),1),days=round(float(lref.loc['today (2011-2025)','days_without_groundwater_flow']),1),any=round(float(lref.loc['today (2011-2025)','days_any_flow']),1)),
        ref=dict(store=round(float(lref.loc['1961-1990','store_mil_m3']),1),days=round(float(lref.loc['1961-1990','days_without_groundwater_flow']),1),any=round(float(lref.loc['1961-1990','days_any_flow']),1)),
        fit=dict(n=int(len(lr)),days=[round(float(lfit.loc['dryb_small','rmse']),1),round(float(lfit.loc['dryb_small','r2']),2)],store=[round(float(lfit.loc['store_total','rmse'])),round(float(lfit.loc['store_total','r2']),2)]),
        runs=[[round(float(a.goal1_pct),1),round(float(a.goal2_pct),1),int(a.front),0 if str(a.round)=='0' else 1] for a in lr.itertuples()],
        eff=[dict(n=_lvlab(a),s=round(float(a.d_store_mil_m3)),g1=round(float(a.goal1_pct),1),d=round(float(a.d_days_without_groundwater_flow),1),g2=round(float(a.goal2_pct),1),q=round(float(a.d_q355_outlet),2)) for a in le.itertuples()],
        port=[dict(n=a.portfolio.replace('m3','m³'),g1=round(float(a.goal1_pct)),g2=round(float(a.goal2_pct)),days=round(float(a.days_without_groundwater_flow)),km=round(float(a.goal2_km_pct)),q=round(float(a.q355_outlet_pct)),qm=round(float(a.qmean_outlet_pct)),
                   ret=round(float(a.retention_mil_m3)),forest=round(float(a.forest_converted_km2)),drains=round(float(a.drains_closed_km2)),seal=round(float(a.sealed_soaked_km2)),spring=round(100*float(a.spring)),fodder=round(100*float(a.fodder)),soil=round(float(a.soil_care_pct)),ponds=round(float(a.ponds_km2)),tofor=round(float(a.arable_to_forest_km2))) for a in lc.itertuples()])
if os.path.exists(T+'levers_chosen_future.csv'):
    lf=pd.read_csv(T+'levers_chosen_future.csv')
    LV['fut']={a.portfolio.replace('m3','m³'):[round(float(a.days_median)),round(float(a.days_min)),round(float(a.days_max)),int(a.models)] for a in lf.itertuples()}
if os.path.exists(T+'levers_chosen_assumptions.csv'):
    la=pd.read_csv(T+'levers_chosen_assumptions.csv')
    LV['ass']={n.replace('m3','m³'):[round(float(g.goal2_pct.min())),round(float(g.goal2_pct.max()))] for n,g in la.groupby('portfolio')}
D['levers']=LV
v=pd.read_csv(T+'validation_summary.csv'); D['kge']=[dict(p=a.period,c=bool(a.calibrated),n=int(a.n),k=round(a.kge,3)) for a in v.itertuples()]
h=pd.read_csv(T+'hist_profiles.csv'); D['prof']=[dict(n=a.profile,r=a.river,p=a.period,qn=a.q_mean_natural,qa=a.q_mean_actual,ln=a.q355_natural,la=a.q355_actual,qo=(None if pd.isna(a.q_mean_observed) else a.q_mean_observed),lo=(None if pd.isna(a.q355_observed) else a.q355_observed)) for a in h.itertuples()]
# --- water use, forest, demand: series kept from the previous payload, tests refreshed from the tables
old=json.load(open('docs/explainer/data.json'))
U=old['use']; ut=pd.read_csv(T+'use_history_test.csv')
U['test']=[dict(k=a.case,m=round(a.mean_flow,1),s=round(a.summer_flow,1),q=round(a.q355,1),qs=round(a.q355_under_150km2,1),qb=round(a.q355_over_1000km2,1)) for a in ut.itertuples()]
D['use']=U
def cut_table(f):
    c=pd.read_csv(T+f).set_index(['periods','measure']); real='2003-2017 to 2019-2025'; pl='placebo: 1991-2004 to 2005-2017'
    q=lambda m,i,p=real: round(float(c.loc[(p,m),f'quartile_{i}']),1)
    return dict(cut=[dict(q=lab,mean=q('mean_vs_model',i),summer=q('summer_vs_model',i),q355=q('q355_vs_model',i),placebo=q('summer_vs_model',i,pl)) for i,lab in zip(range(1,5),['2 %','4.5 %','9 %','17 %'])],
                rho={m:[round(float(c.loc[(real,m+'_vs_model'),'rho']),2),round(float(c.loc[(real,m+'_vs_model'),'rho_controlled']),2)] for m in ['mean','summer','q355']})
def gap_table(f):
    g=pd.read_csv(T+f); g=g[g.period.isin(['1991-2002','2003-2017','2019-2025'])]
    return [dict(p=a.period.replace('-','–'),pts=round(a.gap_points,1),mm=round(a.gap_mm,1),lo=round(a.mm_forest_third_1,1),mid=round(a.mm_forest_third_2,1),hi=round(a.mm_forest_third_3,1),rho=round(a.rho_forest,2)) for a in g.itertuples()]
F=cut_table('forest_cut_test_before.csv'); F['gap']=gap_table('forest_gap_periods_before.csv')
F['after']=cut_table('forest_cut_test.csv'); F['gap_after']=gap_table('forest_gap_periods.csv')
D['forest']=F
rf=pd.read_csv('data/model/radiation_factor.csv'); rf=rf[(rf.year>=1961)&(rf.year<=2025)]
gt=pd.read_csv(T+'gap_test.csv').set_index('case')
gb=pd.read_csv(T+'gap_blocks.csv'); g0=pd.read_csv(T+'gap_blocks_before.csv')
sn=pd.read_csv(T+'snow_days.csv'); pan=pd.read_csv(T+'demand_pan.csv'); di=pd.read_csv(T+'demand_inputs.csv')
cg=pd.read_csv(T+'validation_change_gauges.csv').dropna(subset=['dq_obs','dq_actual'])
D['demand']=dict(
    rad=dict(year=rf.year.tolist(),warm=rf.warm.round(3).tolist(),cold=rf.cold.round(3).tolist(),n=rf.warm_stations.astype(int).tolist()),
    gap=[dict(k=k,m=round(float(gt.loc[k,'mean_2011-2025']),1),s=round(float(gt.loc[k,'summer_2011-2025']),1),q=round(float(gt.loc[k,'q355_2011-2025']),1)) for k in gt.index],
    now=dict(m=round(float(pc(cg.dq_actual).median()),1),q=round(float(pc(cg.dq355_actual.dropna()).median()),1),mo=round(float(pc(cg.dq_obs).median()),1),qo=round(float(pc(cg.dq355_obs.dropna()).median()),1)),
    blocks=dict(years=gb.years.tolist(),before=g0.year.tolist(),after=gb.year.tolist(),winter=gb.winter.tolist(),spring=gb.spring.tolist(),summer=gb.summer.tolist(),autumn=gb.autumn.tolist()),
    snow=[dict(b=a.band,n=int(a.stations),o1=round(a.obs_1961_1990),m1=round(a.model_1961_1990),o2=round(a.obs_2011_2025),m2=round(a.model_2011_2025)) for a in sn.itertuples()],
    pan={c:round(float(pan[c].median()),1) for c in ['pan','before','interpolation','now','now_wind_constant']},
    inputs=di.round(2).where(di.notna(),None).to_dict('records'))
am=pd.read_csv(T+'aq_memory.csv'); ab=pd.read_csv(T+'aq_memory_blocks.csv'); at=pd.read_csv(T+'aq_test.csv').rename(columns={'Unnamed: 0':'case'}); ag=pd.read_csv(T+'aq_test_gauges.csv')
runs=[c for c in ag.columns if c.startswith('t')]
D['aq']=dict(mem=[dict(k=a.kind,r=a.rock,n=int(a.n),t=a.tau_median,lo=a.tau_q25,hi=a.tau_q75,long=round(100*a.share_2y_or_more)) for a in am.itertuples()],
    blocks=dict(years=ab.years.tolist(),obs=ab.measured.tolist(),model=ab.model.tolist()),
    test=[dict(k=a.case,tx=(None if pd.isna(a.transmissivity_x) else round(a.transmissivity_x,2)),sx=(None if pd.isna(a.storage_x) else round(a.storage_x,2)),m=round(a.mean_flow_change,1),q=round(a.q355_change,1),
               g91=(None if pd.isna(a._10) else round(a._10,1)),g21=(None if pd.isna(a._16) else round(a._16,1)),rho=(None if pd.isna(a.boreholes_rho) else round(a.boreholes_rho,2))) for a in at.itertuples()],
    gauges=[dict(g=a.gauge,p=a.period,o=a.measured,m=a.model,lo=float(min(getattr(a,c) for c in runs)),hi=float(max(getattr(a,c) for c in runs))) for a in ag.itertuples()])
wf=pd.read_csv('data/model/wind_factor.csv').dropna(subset=['professional']); wg=pd.read_csv(T+'wind_groups.csv'); wt=pd.read_csv(T+'wind_test.csv')
D['wind']=dict(year=wf.year.tolist(),pro=(100*wf.professional).round(1).tolist(),all=(100*wf.all_stations).round(1).tolist(),era5=(100*wf.era5).round(1).tolist(),
    groups=[dict(g=a.group,n=int(a.n),c=round(a.change_median,1),lo=round(a.change_q25,1),hi=round(a.change_q75,1),fd=round(a.change_step_robust,1),e=round(a.era5_change,1)) for a in wg.itertuples()],
    test=[dict(k=a.case,m=round(a.mean_flow_change,1),q=round(a.q355_change,1),s=round(a.summer_flow_change,1),kc=(None if pd.isna(a.kge_1981_2010) else round(a.kge_1981_2010,3)),kl=(None if pd.isna(a.kge_2011_2025) else round(a.kge_2011_2025,3)),
               g91=(None if pd.isna(a._8) else round(a._8,1)),g21=(None if pd.isna(a._14) else round(a._14,1))) for a in wt.itertuples()])
gm=pd.read_csv(T+'gap_months.csv')
D['months']=dict(o=gm.measured.round(1).tolist(),m=gm.model.round(1).tolist(),on=gm.measured_no_flood_years.round(1).tolist(),mn=gm.model_no_flood_years.round(1).tolist(),ot=gm.measured_typical.round(1).tolist(),mt=gm.model_typical.round(1).tolist(),sep=[float(gm.sep_2024_measured[0]),float(gm.sep_2024_model[0])])
fe=pd.read_csv(T+'flood_events.csv'); fb=pd.read_csv(T+'flood_events_before.csv').set_index('event'); ft=pd.read_csv(T+'flood_test.csv',index_col=0); ay=pd.read_csv(T+'autumn_years.csv')
fn=ft.loc['model now']; fp=ft.loc['calib_flood/theta.json']; fs=ft.loc['calib_flood/theta_split_sample.json']; fc=ft.loc['calib_ctrl/theta.json']
D['floods']=dict(ev=[dict(n=a.event,g=int(a.gauges),rm=round(a.rain_model),re=round(a.rain_era5),ro=round(a.rain_eobs),so=round(100*a.share_measured),sm=round(100*a.share_model),sb=round(100*fb.share_model[a.event]),
        v0=round(float(fn['volume '+a.event]),2),v1=round(float(fp['volume '+a.event]),2),p0=round(float(fn['peak '+a.event]),2),p1=round(float(fp['peak '+a.event]),2)) for a in fe.itertuples()],
    fit=dict(now=[round(float(fn.kge_2011_2025_fitted),2),round(float(fn.kge_2011_2025_other),2)],path=[round(float(fp.kge_2011_2025_fitted),2),round(float(fp.kge_2011_2025_other),2)],
             split=[round(float(fs.kge_2011_2025_fitted),2),round(float(fs.kge_2011_2025_other),2)],ctrl=[round(float(fc.kge_2011_2025_fitted),2),round(float(fc.kge_2011_2025_other),2)],
             q=[round(float(ft.loc['measured'].q355_change),1),round(float(fn.q355_change),1),round(float(fp.q355_change),1)],
             su=[round(float(ft.loc['measured'].summer_flow_change),1),round(float(fn.summer_flow_change),1),round(float(fp.summer_flow_change),1)]))
vs=pd.read_csv(T+'validation_summary.csv'); vv=vs[vs.period=='val 2011-2025'].set_index('calibrated').kge
D['floods']['val']=dict(before=[0.610,0.519],now=[round(float(vv[True]),2),round(float(vv[False]),2)])   # before: validation of the model without the heavy-rain path
D['autumn']=dict(year=ay.year.tolist(),lo=ay['Aug-Dec low'].tolist(),ty=ay['Aug-Dec typical'].tolist(),hi=ay['Aug-Dec high'].tolist(),sp=ay['Feb-Jun typical'].tolist())
# --- the plan: back to the level of 1961-1970
import geopandas as gpd
o=pd.read_csv(T+'feasible_catchments.csv',index_col=0); pr=pd.read_csv(T+'feasible_programmes.csv').set_index('programme')
fa=pd.read_csv(T+'feasible_attribution.csv'); fq2=pd.read_csv(T+'feasible_future.csv')
un=gpd.read_file('data/model/units.gpkg').set_index('uid'); rv=gpd.read_file('data/model/reaches.gpkg'); rv=rv[rv.strahler>=5]
x0,y0,x1,y1=un.total_bounds; sc=1000/(x1-x0)
def _ring(c):
    q=[(round((a-x0)*sc),round((y1-b)*sc)) for a,b in c]; q=[k for i,k in enumerate(q) if i==0 or k!=q[i-1]]
    return 'M'+'l'.join([f'{q[0][0]} {q[0][1]}']+[f'{b[0]-a[0]} {b[1]-a[1]}' for a,b in zip(q,q[1:])])
def _poly(g): return ''.join(_ring(k.exterior.coords)+'z' for k in (g.geoms if g.geom_type.startswith('Multi') else [g]))
def _line(g): return ''.join(_ring(k.coords) for k in (g.geoms if g.geom_type.startswith('Multi') else [g]))
a=o[o.least_effort_pct.notna()].copy(); b=o[o.least_effort_pct<=50]; k_=o[o.core]
sh=un.loc[a.index].geometry.simplify_coverage(250) if hasattr(un.geometry,'simplify_coverage') else un.loc[a.index].geometry.simplify(250)
w=lambda d,c: float((d[c]*d.km).sum()/d.km.sum()); gwm=lambda d,c: float((d[c]*d.area).sum()/1000)
PG=lambda k: dict(days=round(float(pr.loc[k,'dry_days'])),gap=round(float(pr.loc[k,'stream_gap_closed_pct'])),gw=round(float(pr.loc[k,'groundwater_gap_closed_pct'])),n=int(pr.loc[k,'catchments_back']),km=round(float(pr.loc[k,'small_streams_back_km'])))
fq2['sh']=100*fq2.priority_km_at_1960s/fq2.priority_km; gg=fq2.groupby('programme')
D['plan']=dict(h=round((y1-y0)*sc),outline=_poly(un.union_all().simplify(500)),rivers=''.join(_line(g) for g in rv.geometry.simplify(300)),
    c=[[_poly(sh[i]),0 if r.core else (1 if r.least_effort_pct<=50 else 2),('' if pd.isna(r.river) else r.river),round(float(r.km),1),round(float(r.ref)),round(float(r.today)),round(float(r.days_at_half)),round(float(r.days_at_full))] for i,r in a.iterrows()],
    n=[int(o.core.sum()),int((o.least_effort_pct<=50).sum()-o.core.sum()),int(o.least_effort_pct.isin([75,100]).sum()),int(o.least_effort_pct.isna().sum())],
    cause=[dict(k=r.case,d=int(r.small_stream_dry_days+.5),r=round(r.recharge_mm),g=round(r.groundwater_mil_m3)) for r in fa.itertuples()],
    prog={k:PG(k) for k in ('feasible_low','feasible_central','feasible_high','maximum25_central','maximum50_central','maximum75_central','maximum_low','maximum_central','maximum_high')},
    p=dict(n=len(b),km=round(b.km.sum()),a=round(b.area.sum()),d0=round(w(b,'today')),d1=round(w(b,'days_at_half')),ref=round(w(b,'ref')),g0=round(gwm(b,'groundwater_today_mm')),g1=round(gwm(b,'groundwater_at_half_mm')),gref=round(gwm(b,'groundwater_1960s_mm'))),
    core=dict(n=len(k_),km=round(k_.km.sum()),a=round(k_.area.sum()),d0=round(w(k_,'today')),d1=round(w(k_,'days_at_half')),ref=round(w(k_,'ref'))),
    fut={k:[round(float(v)) for v in (g.priority_dry_days.median(),g.priority_dry_days.min(),g.priority_dry_days.max(),g.sh.median(),g.sh.min(),g.sh.max())] for k,g in gg if k in ('today','maximum50_central','maximum_central')})
print('plan', len(json.dumps(D['plan'],ensure_ascii=False)), 'chars', D['plan']['p'], D['plan']['core'], D['plan']['fut'], D['plan']['n'])
s=json.dumps(D,ensure_ascii=False,separators=(',',':'))
open('docs/explainer/data.json','w').write(s); print(len(s))
print(len(D['change']), D['change'][0]); print(D['vranov']); print(D['kc']['factor']['1960s']); print(D['measures']['danube_4']); print(D['future'][1]); print(fq.columns.tolist())
# --- build the page: the payload goes into the template
html=open('docs/explainer/template.html').read()
# numbers in the text of the lever part come from the tables: {{key}} in the template
lp=pd.read_csv(T+'levers_portfolios.csv').set_index('search'); L0=le.sort_values('goal2_pct',ascending=False)
def _e(k,c,hi=True):
    r=le[le.lever==k].sort_values('value'); return float((r.iloc[-1] if hi else r.iloc[0])[c])
short={'forest_mix':'forest conversion','ret_flysch':'retention in the flysch','ret_crystalline':'retention in crystalline rock','ret_neogene':'retention in the Neogene basins','unseal':'soaking away sealed runoff',
       'spring':'more spring cereals','fodder':'less perennial fodder','drains':'closing drains','to_forest':'arable land to forest','ret_culm':'retention in the Culm','ret_cretaceous_perm':'retention in Cretaceous and Permian rock'}
top=[f"{short[r.lever]} ({r.goal2_pct:.0f}\u00a0%)" for r in L0.head(5).itertuples()]
P0=lc.set_index(lc.index); dd='d_days_without_groundwater_flow'
V=dict(full1=P0.goal1_pct[0],full2=P0.goal2_pct[0],half2=P0.goal2_pct[2],quarter2=lp.loc['ambition 0.25: fewest dry days','goal2_pct'],nocrop2=P0.goal2_pct[4],nocroph2=P0.goal2_pct[5],st1=P0.goal1_pct[1],st2=P0.goal2_pct[1],
       q=P0.q355_outlet_pct[0],qm=P0.qmean_outlet_pct[0],soild=_e('soil_cap',dd),pondd=_e('ponds',dd),r25=lp.loc['retention 25 mil. m3: fewest dry days','goal2_pct'],r100=lp.loc['retention 100 mil. m3: fewest dry days','goal2_pct'])
for k,v in V.items(): html=html.replace('{{'+k+'}}',f'{v:.0f}')
for k,c in (('fl','ret_flysch'),('cr','ret_crystalline'),('ne','ret_neogene')): html=html.replace('{{'+k+'d}}',f'{abs(_e(c,dd)):.1f}')
html=html.replace('{{order}}',', '.join(top)); assert '{{' not in html, html[html.index('{{'):][:60]
assert html.count('__DATA__')==1
open('docs/explainer/index.html','w').write(html.replace('__DATA__',s.replace('</','<\\/')))
