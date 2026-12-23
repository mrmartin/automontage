"""Why recharge and small streams fell since the 1960s: today's land and water use with the rain, the demand or both of 1961-1970.

    python -m voda.model.attribution none|p|pet|both 60|90     # 60: 1961-1970, 90: 1961-1990
"""
import sys, numpy as np, pandas as pd
from voda.model import levers
from voda.model.basin import Basin
case=sys.argv[1]; per=sys.argv[2]          # pet|p|both|none ; 60 -> 1961-1970, 90 -> 1961-1990
b=Basin("1961-01-01","2025-12-31")
t=b.time; yr=t.year.values; mo=t.month.values
ref=(yr<=1970) if per=='60' else (yr<=1990); now=yr>=2011
f=dict(P=b.P[:,yr>=1996].copy(),T=b.T[:,yr>=1996].copy(),PET=b.PET[:,yr>=1996].copy())
mo2=mo[yr>=1996]
for m in range(1,13):
    for k,on in (('P',case in('p','both')),('PET',case in('pet','both')),('T',case in('pet','both'))):
        if not on: continue
        X=getattr(b,k); a=X[:,ref&(mo==m)].mean(1); c=X[:,now&(mo==m)].mean(1)
        s=mo2==m
        if k=='T': f[k][:,s]+= (a-c)[:,None]
        else: f[k][:,s]*= (a/np.maximum(c,1e-6))[:,None]
del b
e=levers.Evaluator(); f['time'],f['month']=e.b.time,e.b.month
f={k:(np.ascontiguousarray(v,np.float32) if k in('P','T','PET') else v) for k,v in f.items()}
e.forcing=f
# start state: a warm-up pass of the changed climate
r=e.b.run(e.theta,forcing=f); e.state=r['state']; del r
o=e.run({})
print(case,per,{k:round(float(o[k]),1) for k in('recharge_mm','aet_mm','quick_mm','base_mm','store_gw','store_soil','dryb_small','dryb_o2','dry90b_km')},flush=True)
