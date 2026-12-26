# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Quantify notable surface departures from the accepted v10 by source part.
No pass by aggregate difference. Highlight where close inspection is needed.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit49 import *
def cloud(a,n):
    p,d,f=a.geo[n]
    p=apply(p,a.rest[a.driver[n]])
    tr=p[np.array(f)]
    return tree(p,f),tr
def audit(ref,a,n):
    left,m=cloud(ref,n)
    right,t=cloud(a,n)
    def compare(b,f,original):
        p=f.mean(1)
        if original:
            p=np.vstack([p,np.unique(f.reshape(-1,3),axis=0)])
        gaps=[b.find_nearest(v)[-1] for v in p.tolist()]
        v=np.array(gaps)*1000
        j=v.argmax()
        return np.round([np.percentile(v,90),np.percentile(v,99),v[j],*((p[j]+[0,0,7.3405])*1000)],3).tolist()
    return dict(source=compare(right,m,True),reduced=compare(left,t,False))
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    local='local' in args
    if local:args.remove('local')
    ref=Ship(True);a=Ship('local' if local else False)
    d={n:audit(ref,a,n) for n in a.geo if not args or n in args}
    for n in sorted(d,key=lambda n:-d[n]['reduced'][2])[:20]:
        print(n, [round(x,1) for x in d[n]['source'][:3]], [round(x,1) for x in d[n]['reduced']])
    if not args:dump(scratch/('delta-'+a.sha[:12]+'.json'),d)
