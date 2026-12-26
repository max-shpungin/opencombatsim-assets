# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Recover the local triangle allowance entirely inside the centre barrel."""
import numpy as np
from stand51 import mirror
from surface import Surface
from cuts58 import overlap
from belly58 import mm,flat
from slotcheck51 import manifold

def inside(t,hand,skin,material,limit=80):
    s=1 if hand=='R' else -1
    t=mirror(t,s)
    a=mm(t)
    body=mm(mirror(skin,s))
    body=body[(body[:,:,2].max(1)>6000.)&(body[:,:,2].min(1)<7500.)&(body[:,:,0].max(1)>0.)]
    side=Surface(body,(1,2),1)
    floor=Surface(body)
    top=Surface(body,(0,2),1)
    def depth(p):
        u=side.sample(p[:,1:])[:,0]-p[:,0]
        v=p[:,1]-floor.sample(p[:,[0,2]])[:,1]
        w=top.sample(p[:,[0,2]])[:,1]-p[:,1]
        return np.minimum(u,np.minimum(v,w))
    v,src,index=np.unique(a.reshape(-1,3),axis=0,return_index=True,return_inverse=True)
    index=index.reshape(-1,3)
    available=depth(v)>3.5
    normals=flat(a)
    # The full one-ring around a vertex, including faces that disappear,
    # must be inside and stay inside. The exterior perimeter is immutable.
    safe=available[index].all(1)
    original=index.copy()
    allowed=np.setdiff1d(index,np.unique(index[~safe]))
    fixed=np.ones(len(v),bool);fixed[allowed]=False
    origin=np.arange(len(index))
    ops=[]
    while len(ops)<limit:
        edges=np.vstack([index[:,[0,1]],index[:,[1,2]],index[:,[2,0]]])
        pool=edges[~fixed[edges[:,0]]]
        if not len(pool):break
        i,j=pool.T
        length=np.linalg.norm(v[i]-v[j],axis=1)+2.*fixed[j]
        for k in np.lexsort((j,i,np.round(length,4))):
            a0,a1=pool[k]
            touched=(index==a0).any(1);base=(index==a1).any(1)
            if len(np.intersect1d(index[touched],index[base]))!=4:continue
            keep=~(touched&base)
            assert (~keep).sum()==2
            stay=touched&keep
            local=index[stay].copy()
            local[local==a0]=a1
            pts=v[local]
            turn=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
            if np.linalg.norm(turn,axis=1).min()<.8:continue
            if (normals[origin[stay]]*flat(pts)).sum(1).min()<.28:continue
            if len(overlap(pts,v[index[~touched]])) or len(overlap(pts)):continue
            index[stay]=local
            origin=origin[keep];index=index[keep]
            ops.append((int(a0),int(a1)))
            break
        else:break
    change=(index!=original[origin]).any(1)
    assert safe[origin[change]].all()
    assert np.array_equal(index[~change],original[origin[~change]])
    weights=np.array([(i,j,12-i-j)for i in range(13)for j in range(13-i)])/12.
    pts=np.vstack([v[index[change]],v[original[np.setdiff1d(np.arange(len(original)),origin[~change])]]])
    dep=depth((weights@pts).reshape(-1,3))
    print(hand,'simplified concealed corners',len(ops),'changes',change.sum(),'least depth',dep.min().round(2))
    assert dep.min()>2.5 and not len(overlap(v[index]))
    result=t[origin].copy()
    tags=material[origin]
    result[change,:,:3]=t[:,:,:3].reshape(-1,3)[src[index[change]]]
    result[change,:,3:6]=flat(v[index[change]])[:,None]
    # Keep the station coordinate of each panel even within the closed
    # fuselage. Carry the cross coordinate by interpolation on the old face.
    for i in np.flatnonzero(change):
        j=origin[i]
        xyz=v[original[j]]
        q=(v[index[i]]-xyz[0])@np.linalg.pinv(xyz[1:]-xyz[0])
        uv=t[j,:,6:8]*4096.
        proj=uv[0]+q@(uv[1:]-uv[0])
        if tags[i]==77 and (abs(uv[:,0]-(1525.+.802*(xyz[:,2]-6000.)))<.01).all():
            proj[:,0]=1525.+.802*(v[index[i],2]-6000.)
        if (proj<3.).any() or (proj>4093.).any():
            proj[:,1]=uv[:,1].mean()+np.array([-1.,2.,-.5])
            if (proj[:,0]<3.).any() or (proj[:,0]>4093.).any():
                proj[:,0]=1525.+.802*(v[index[i],2]-6000.)
        result[i,:,6:8]=proj/4096.
    manifold(mm(result))
    return mirror(result,s),tags
