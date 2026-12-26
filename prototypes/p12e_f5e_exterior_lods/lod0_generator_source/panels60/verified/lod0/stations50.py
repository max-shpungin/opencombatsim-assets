# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Restore selected station samples lost to reduction. Keep the released wheel-opening perimeter."""
from data49 import *
from scan49 import get
import subprocess

def cdt(sets):
    data=scratch/'thigh.json'
    dump(data,[a for a,b in sets])
    subprocess.run(['blender','-b','--factory-startup','--python-exit-code','1','-P',
                    str(here/'triangulate49.py'),'--',str(data)],check=True)
    return [fn(tri) for (a,fn),tri in zip(sets,load(data.with_suffix('.solved')))]

def rim(tris):
    x=tris.reshape(-1,12)
    _,i,t=np.unique(x[:,:3],axis=0,return_index=True,return_inverse=True)
    f=t.reshape(-1,3)
    edges,n=np.unique(np.sort(np.stack([f,f[:,[1,2,0]]],axis=2).reshape(-1,2),axis=1),axis=0,return_counts=True)
    ids,idx=np.unique(edges[n==1],return_inverse=True)
    return x[i[ids]],idx.reshape(-1,2)

def inside(v,edges,q):
    a,b=v[edges].transpose(1,0,2)
    x,y=q.T[:,:,None]
    return ((((a[:,1]>y)!=(b[:,1]>y))&
           (x<a[:,0]+(b[:,0]-a[:,0])*(y-a[:,1])/(b[:,1]-a[:,1]+1.e-29))).sum(1)%2)==1

def zone(x):
    v=x[:,:,7]*4096
    d=x[:,:,2]+7.3405
    return (v.min(1)>1666.38)&(v.max(1)<2204.01)&(d.min(1)>7.19999)&(d.max(1)<10.69001)

def side(data,master,hand):
    skin=data[zone(data)]
    edge,chain=rim(skin)
    rows=master.reshape(-1,12)
    # Choose chord spacing from local curvature. Keep the full run of
    # governing stations where the width turns back out over the gear.
    keep=[[],[76,82,88,94],[76,82,88,94],[76,82,88,94],
          [76,80,84,88,92,96],[76,80,84,88,92,96,100],
          [76,80,84,88,92,96,100],[76,80,84,88,92,96,100,102],
          [76,80,84,88,92,96,100,102],[76,80,84,88,92,96,100,102],
          [74,78,82,84,86,88,90,92,94,96,98,100,102,104.45],
          [74,78,82,84,86,88,90,92,94,96,98,100,102,104.45]]
    selected=[]
    u=rows[:,6]*4096;v=rows[:,7]*4096
    for k,ds in enumerate(keep):
        for d in ds:
            mask=(abs(u-18.-(d-72)*56)<.01)&(abs(v-1666.4-44.8*k)<.01)
            assert mask.any(),(hand,k,d)
            selected.append(rows[mask][0])
    def coord(rows):return rows[:,6:8]*[1460,4096]
    pts=coord(edge)
    chosen=np.array(selected)
    q=coord(chosen)
    ok=inside(pts,chain,q)&(np.linalg.norm(q[:,None]-pts[None],axis=2).min(1)>.05)
    vertices=np.vstack([edge,chosen[ok]])
    points=coord(vertices)
    def solve(indices):
        f=np.array(indices)
        f=f[inside(points,chain,points[f].mean(1))]
        tri=vertices[f]
        p=tri[:,:,:3];n=normalize(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
        orient=(n*tri[:,:,3:6].mean(1)).sum(1)
        if orient.mean()<0:tri=tri[:,::-1];orient*=-1
        assert orient.min()>.45,(hand,orient.min(),tri[orient.argmin(),:,:3])
        border,edges=rim(tri)
        assert np.array_equal(border[:,:3],edge[:,:3]) and np.array_equal(edges,chain)
        print('Cowl rings',hand,len(skin),'to',len(tri))
        return tri
    return [points.tolist(),chain.tolist()],solve

def redo(f,m):
    high,ids=get(Read(),'Airframe')
    groups=[9,77]
    rings=cdt([side(f[m==k],high[ids==k],k) for k in groups])
    keep=~(zone(f)&np.isin(m,groups))
    return np.vstack([f[keep],*rings]),np.concatenate([m[keep]]+[np.full(len(x),k,m.dtype) for x,k in zip(rings,groups)])

def reduce_ring(t,m,side):
    # The 78 short lines at 7.200 m are subdivisions of thirteen straight
    # chords on the receiving barrel. Use the same fourteen end points on
    # both sides of this interface. No loss of the section or the roll.
    p=t[:,:,:3];at=(abs(p[:,:,2]+.1405)<1.e-6)&(m[:,None]==77)
    u,idx,inv=np.unique(p[at],axis=0,return_index=True,return_inverse=True)
    assert len(u)==79
    order=np.argsort(u[:,1])
    rein=t[at][idx][order]
    # Keep the less oblique adjacency on a fan where the opposite
    # vertex switches between knots. Endpoints remain identical.
    ring=t[at][idx].copy()
    ring[order]=rein[6*np.rint(np.arange(79)/6).astype(int)]
    t[at]=ring[inv]
    keep=(np.linalg.norm(p-np.roll(p,-1,axis=1),axis=2).min(1)>1.e-9)
    assert (~keep).sum()==65
    tr=t[keep]
    sel=(abs(tr[:,:,2]+.1405)<1.e-6).any(1)&(m[keep]==77)
    q=tr[sel,:,:3]
    n=normalize(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    score=(n*tr[sel,:,3:6].mean(1)).sum(1)
    assert score.min()>.55,(side,score.min(),q[score.argmin()])
    return tr,m[keep]
