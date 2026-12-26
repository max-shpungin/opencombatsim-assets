# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit49 import *
from collections import Counter
def owner(a,k):
    while k not in a.mobile and k in a.ob.parents:k=a.ob.parents[k]
    return k
def groups(a):
    a.mobile={n for clip in a.clips for n,k in clip}|set(a.law)
    result={}
    for n in a.geo:result.setdefault(owner(a,n),[]).append(n)
    return result
def seen(a,names,angles,steps,measure=True):
    positions=[];faces=[];info={}
    assignment={}
    count=0
    for n in names:
        p,d,ix=a.geo[n]
        if d.any():continue
        pos=apply(p,a.rest[n])
        positions.append(pos);ix=np.array(ix)
        mask=~np.isin(a.mat[n],[21,20,61,62,76,24])
        faces.append(ix[mask]+count)
        count+=len(pos)
        pts=pos[ix]
        normal=normalize(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]))
        info[n]=pts,normal
    if not faces:return {}
    bvh=tree(np.concatenate(positions),np.concatenate(faces).tolist())
    ids=np.arange(angles)
    x=2*((ids+.5)/angles)-1;h=np.sqrt(1-x*x)
    ph=ids*np.pi*(3.-np.sqrt(5.))
    test=np.stack([x,h*np.cos(ph),h*np.sin(ph)],axis=1)
    for n,(p,normal) in info.items():
        if measure and sys.argv[sys.argv.index('--')+2:] and n not in sys.argv[sys.argv.index('--')+2:]:continue
        live=np.zeros(len(p),bool)
        live[np.isin(a.mat[n],[21,20,61,62,76,24])]=True
        center=p.mean(1)
        # A clear ray to the outside in any pose is sufficient. Only parts
        # that share the same rigid motion are allowed to cast a shadow.
        for k in range(steps):
            idx=np.nonzero(~live)[0]
            if not len(idx):break
            pts=center[idx] if not k else center[idx]*.023+p[idx,k-1]*.977
            q=normal[idx]
            for j,d in enumerate(test):
                dom=(q@d>.01)&~live[idx]
                if not dom.any():continue
                points=pts[dom]+d*.000006
                aim=Vector(d)
                okay=np.array([bvh.ray_cast(pt,aim)[0] is None for pt in points.tolist()])
                live[idx[dom][okay]]=True
        assignment[n]=np.flatnonzero(~live).tolist()
    return assignment
if __name__=='__main__':
    a=Ship('local')
    test=groups(a)
    angle=int(sys.argv[sys.argv.index('--')+1])
    detail={}
    chosen=sys.argv[sys.argv.index('--')+2:]
    for k,names in test.items():
        if len(names)==1 and len(a.rows[names[0]])<90:continue
        if chosen and not set(chosen).intersection(names):continue
        detail.update(seen(a,names,angle,1 if angle<=32 else 4))
    dump(scratch/f'covered{angle}.json',detail)
    print('hidden',sum(len(v) for v in detail.values()))
    print(sorted(((k,len(v)) for k,v in detail.items()),key=lambda x:-x[1])[:32])
