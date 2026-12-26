# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Join the exposed LEX sheets on the 905 mm plane, ahead of the well.

The two v10 blocks use different chordwise stations on the same boundary.
The opposing end walls can catch light through the interpolated V. Use a
single ordered set of knots, with equal weight for both original profiles.
Keep station, span and the boundary of each moving part intact.
"""
from data49 import *
def splice(r,m):
    on=abs(abs(r[:,:,0])-.905)<.00001
    d=r[:,:,2]+7.3405
    first=d<=9.05501
    hidden=on.all(1)&(m==16)&first.all(1)
    assert hidden.sum()==68
    drop=hidden.copy()
    added=[];tags=[]
    for paint in (78,22 if r[:,:,0].mean()<0 else 79):
        lip=on&first&(m==paint)[:,None]
        # Each profile is single-valued in station. Keep all of the
        # knots, including adjacent samples around the nose radius.
        paths=[]
        for sign in (-1,1):
            use=lip&(sign*(abs(r[:,:,0])-.905)>.00001).any(1)[:,None]
            rows=r[use]
            s,index=np.unique(rows[:,2],return_index=True)
            paths.append(rows[index])
        a,b=paths
        assert abs(a[0,2]-b[0,2])<1.e-6 and abs(a[-1,2]-b[-1,2])<1.e-6
        stations=np.unique(np.round(np.r_[a[:,2],b[:,2]],7))
        def profile(x):
            return np.stack([np.interp(stations,x[:,2],k)for k in x.T],1)
        start=profile(a);end=profile(b)
        common=(start+end)*.5
        common[[0,-1],2]=a[[0,-1],2]
        common[:,3:6]=normalize(common[:,3:6])
        # The two aft boundaries terminate on the wheel well end wall.
        # Move both sides of each of those joints with the sheet.
        for i in (0,-1):
            for path in (a,b):
                mask=(np.max(abs(r[:,:,:3]-path[i,:3]),2)<1.e-6)
                r[mask,:3]=common[i,:3]
        idx=np.searchsorted(stations,np.round(r[lip,2],7))
        r[lip]=common[idx]
        for j in np.where(lip.sum(1)==2)[0]:
            n=int(np.where(~lip[j])[0][0])
            x,y,z=r[j,[n,(n+1)%3,(n+2)%3]]
            k,l=np.searchsorted(stations,np.round([y[2],z[2]],7))
            assert k!=l
            if abs(k-l)<2:continue
            step=1 if l>k else -1
            for i in range(k,l,step):
                added.append([x,common[i],common[i+step]])
                tags.append(paint)
            drop[j]=True
    outp=np.vstack([r[~drop],np.array(added)])
    outm=np.r_[m[~drop],np.array(tags,dtype=m.dtype)]
    check(outp,outm)
    return outp,outm
def check(r,m):
    on=(abs(abs(r[:,:,0])-.905)<.00001)&(r[:,:,2]+7.3405<9.05501)
    assert not np.any(on.all(1)&(m==16))
    stats=[]
    for paint in (78,22 if r[:,:,0].mean()<0 else 79):
        e=on&(m==paint)[:,None]
        j=e.sum(1)==2
        a=r[j][e[j]].reshape(-1,2,r.shape[-1])
        edges,count=np.unique(np.sort(a[:,:,2],axis=1),axis=0,return_counts=True)
        assert (count==2).all(),count
        assert (edges[1:,0]==edges[:-1,1]).all()
        assert len(np.unique(a[:,:,:8].reshape(-1,8),axis=0))==len(edges)+1
        stats.append(len(edges))
    return stats
