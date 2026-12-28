# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Turn the two aft liner pressings down beside the utility lamps.

Owner 30/32 and the installed F-2 sill establish the wrap and seating.
The blend radii are fitted. Keep the actual mating edges and use only
the corresponding blank trim and grey cells. Local glTF millimetres.
"""
import numpy as np
from quadrants import Batch
from structure import SHELL, unit


# Height stations down the instructor pressing and depth of its return.
HEIGHT=(244,301,318,332,348,357,362,423,475)
DEPTH=(300.7,300.7,302,308,323,340,355,354,353)


def bridge(section):
    # The free ends of a new strip may collapse onto an old boundary
    # vertex. Use a single triangle there to preserve the mating edge.
    rows=[]
    for a,b in zip(section,section[1:]):
        for j,k,l,m in zip(a,a[1:],b,b[1:]):
            if k!=m:
                rows.append((j,k,m))
            if j!=l:
                rows.append((j,m,l))
    return np.array(rows)


def post(p,f):
    # The relief for the pilot breaker wing used to tip the normals
    # across the entire 157 mm face. Start the tangent 13 mm above it.
    x,y,z=p.T
    def row(h):
        i=np.flatnonzero((abs(y+h)<.01)|((h==251)&(abs(y+244)<.01)&(z<289)))
        assert len(i)==6, (h,len(i))
        return i[np.argsort(-z[i])]
    a,b,c=map(row,[435,408,251])
    before=p[b]+(p[a]-p[b])*(13/27)
    after=p[b].copy()
    after[:,1]+=13
    p[b]=.25*(before+2*p[b]+after)
    i,j=np.arange(len(p),len(p)+12).reshape(2,-1)
    patch=bridge([a,i,b,j,c])[:,::-1]
    # The same curve forms an edge of the flat landing at Z=288.
    e,=np.flatnonzero((abs(x-436)<.01)&(abs(y+281)<.01))
    g,=np.flatnonzero((abs(x-427)<.01)&(abs(y+275)<.01))
    cap=[[a[-1],i[-1],e],[i[-1],b[-1],e],[b[-1],g,e],
         [b[-1],j[-1],g],[j[-1],c[-1],g]]
    keep=~np.isin(f,b).any(1)
    assert (~keep).sum()==23
    return np.vstack([p,before,after]),np.vstack([f[keep],patch,cap]),keep


def elbow(p,f):
    # Round the instructor's knee between two fixed edge rails. The
    # return below the bend stops against the original taper at -423.
    x,y=p[:,:2].T
    def row(h):
        i=np.flatnonzero((abs(y+h)<.01)&(x>409))
        assert len(i)==7, (h,len(i))
        return i[np.argsort(x[i])][:6]
    a,b,c=map(row,[357,362,423])
    inside=slice(1,-1)
    first,knee,last=[p[r[inside]]for r in (a,b,c)]
    end=knee+(last-knee)*(7/61)
    def sweep(t):
        return (1-t)**2*first+2*t*(1-t)*knee+t*t*end
    p[b[inside]]=sweep(.53)
    i,j=np.arange(len(p),len(p)+8).reshape(2,-1)
    patch=bridge([a,np.r_[b[0],i,b[-1]],b,np.r_[b[0],j,b[-1]],c])
    keep=~np.isin(f,np.r_[a,b,c]).all(1)
    assert (~keep).sum()==20
    return np.vstack([p,sweep(.23),end]),np.vstack([f[keep],patch]),keep


def normals(p,f):
    # Corner angles keep long and narrow faces from dominating the blend.
    out=np.zeros_like(p)
    for j in range(3):
        a,b,c=np.roll(f,j,axis=1).T
        x=unit(p[b]-p[a])
        y=unit(p[c]-p[a])
        v=np.cross(x,y)
        w=np.arctan2(np.linalg.norm(v,axis=1),(x*y).sum(1))
        np.add.at(out,a,w[:,None]*unit(v))
    return unit(out)


def relax(p,f,uv):
    # Develop each triangle flat, then fit neighbouring edges while
    # preserving the shape of each triangle as closely as possible.
    a,b,c=f.T
    e=p[b]-p[a]
    u=unit(e)
    v=unit(np.cross(np.cross(e,p[c]-p[a]),e))
    shape=np.stack((u,v),axis=2)
    local=np.diff(p[f],axis=1)@shape
    gradient=np.linalg.inv(local)@np.diff(np.eye(len(p))[f],axis=1)
    area=np.sqrt(np.linalg.det(local))[:,None,None]
    weighted=(gradient*area).reshape(-1,len(p))
    project=np.linalg.pinv(weighted,rcond=1e-10)
    for _ in range(10):
        transform=gradient@uv
        x=transform[:,0,0]+transform[:,1,1]
        y=transform[:,0,1]-transform[:,1,0]
        rot=(np.c_[x,y,-y,x]/np.hypot(x,y)[:,None]).reshape(-1,2,2)
        uv=project@(area*rot).reshape(-1,2)
    return uv


def chart(p,f,rear):
    x,y,z=p.T
    if rear:
        base=np.interp(-y,HEIGHT,DEPTH)
        arc=np.r_[0,np.cumsum(np.hypot(np.diff(HEIGHT),np.diff(DEPTH)))]
        tex=np.c_[x-435-.85*(z-base),np.interp(-y,HEIGHT,arc)]
    else:
        tex=np.c_[x-.9*(z-288),-y]
    tex=relax(p,f,tex)
    tex-=(tex.min(0)+tex.max(0))*.5
    uv=[128 if rear else 1920,128]+tex*(113/np.abs(tex).max())
    # Keep at least 15 texels of border in the existing shared paint.
    for sample in (uv,uv.astype("f2").astype(float)):
        assert (np.linalg.det(np.diff(sample[f],axis=1))>1.).all()
    return uv


def casting(b,source,flip,rear):
    p,rev=np.unique(b.v[source].reshape(-1,3)*flip,axis=0,return_inverse=True)
    f=rev.reshape(-1,3)
    q,h,keep=(elbow if rear else post)(p,f)
    uv=chart(q,h,rear)
    # Blend the relieved edges, preserving the outer normals and any
    # original hard edges on the cap and the narrow terminal returns.
    n=normals(q,h)
    if not rear:
        straight=np.isclose(q[:,1,None],[-251,-395],atol=.001).any(1)
        n[straight,1]=0
        n[straight]=unit(n[straight])
    old=b.n[source]*flip
    outer=(p[f,1]>-245)|(p[f,1]<-465)
    n[f[outer]]=old[outer]
    per_face=n[h]
    # The end strip may use different normals on its two sides.
    per_face[:keep.sum()][outer[keep]]=old[keep][outer[keep]]
    a0,b0,c0=q[h].transpose(1,0,2)
    g=unit(np.cross(b0-a0,c0-a0))
    dot=(g[:,None,:]*per_face).sum(2)
    assert dot.min()>.35, dot.min()
    corners=np.concatenate((q[h]*flip,per_face*flip,uv[h]),axis=2)
    rows,i=np.unique(corners.reshape(-1,8),axis=0,return_inverse=True)
    return rows[:,:3],rows[:,3:6],rows[:,6:],i.reshape(-1,3)[:,::flip[0]]


def land(b,side,rear):
    flip=[side,1,1]
    x,y,z=(b.v*flip).T
    u,w=b.t.T
    if rear:
        # The last narrow band on each ring is the hidden back seam.
        arc_z=np.interp(-y,HEIGHT,DEPTH)
        select=((x>382)&(x<437.01)&(y>-475.1)&(y<-243.9)&(z>260)&(z<355.1)
                &(z<arc_z+.5)&(u<210)&(w<250))
    else:
        select=((x>389)&(x<439)&(y>-488.1)&(y<-243.9)&(z>287.9)&(z<355.1)
                &(u>1792)&(w<250)&((x<417)|(y<-400)|(z<288.1)))
    mask=select[b.f].all(1)
    assert mask.sum()==(144 if rear else 51)
    source=b.f[mask,::side]
    b.replace(mask,casting(b,source,flip,rear),0)


def apply(a,sheet,repack):
    for rear,station in enumerate(('Front','Rear')):
        b=Batch(a,('CockpitTub_'+station,SHELL))
        assert len(b.runs)==1
        for side in (-1,1):
            land(b,side,rear)
        b.end()
