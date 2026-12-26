# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Join finish boundaries before measuring and budgeting connected shells."""
from data49 import *
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import re
from collections import Counter
def get(ob,n):
    parts=ob.mesh[n]['primitives']
    return np.vstack([asrows(ob,p) for p in parts]),np.repeat([p['material'] for p in parts],[ob.count(p) for p in parts]).astype(np.int32)
def pieces(rows):
    pos,f=uniquep(rows[:,:,:3].astype('f'))
    ng,g=connected_components(csr_matrix((np.ones(f.size),(f.ravel(),f[:,[1,2,0]].ravel())),shape=(len(pos),len(pos))),directed=False)
    labels=g[f[:,0]]
    ids=np.argsort(labels,kind='stable')
    return sorted(np.split(ids,np.cumsum(np.bincount(labels))[:-1]),key=lambda v:(-len(v),v[0]))
def family(n):
    return re.sub('(_[LR])?(_[0-9]+)?$','',n)
if __name__=='__main__':
    ob=Read()
    allct=Counter()
    for n in ob.mesh:
        if sys.argv[1:] and n not in sys.argv[1:]:continue
        r,m=get(ob,n);c=pieces(r)
        result=Counter()
        for i in c:
            b=np.ptp(r[i,:,:3],axis=(0,1))*1000
            dims=sorted(b,reverse=True)
            group=next(j for j,v in enumerate([10,20,40,80,160,350,1.e5]) if dims[0]<v)
            result[group]+=len(i)
            allct[group]+=len(i)
        if not sys.argv[1:]:
            if '_R' in n or re.search('_[0-9]+$',n) and not n.endswith(('00','01')):continue
            print(n,len(c),' '.join(str(result[j]) for j in range(7)),' / ',','.join(str(len(i)) for i in c[:6]))
        else:
            print(n,len(c),'total',len(r))
            stats=Counter()
            for i in c:
                x=r[i,:,:3].reshape(-1,3);dim=np.ptp(x,axis=0)
                key=(len(i),tuple(np.round(dim*1000).astype(int).tolist()),tuple(np.unique(m[i]).tolist()))
                stats[key]+=1
            for (a,b,t),k in stats.most_common() if len(stats)<10 else sorted(stats.items(),key=lambda item:-item[0][0]*item[1])[:18]:
                print(k,'x',a,b,t)
    print(allct)
