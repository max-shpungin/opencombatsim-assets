# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Retain v10 sector boundaries, sealed rim contours and lamp fasteners."""
from lathe49 import *
def dome(t,m):
    # Match the original clocking on both faces. Keep the three exact
    # colour breaks in addition to the regular radial generator samples.
    p,ix=uniquep(t[:,:,:3])
    center=p.mean(0);delta=p-center
    rad=np.linalg.norm(delta[:,[0,2]],axis=1)
    s=np.sign(center[1]-1.330)
    sectors=np.rint(np.arctan2(-delta[:,2]*s,delta[:,0])*36/math.tau).astype(int)%36
    levels=np.unique(np.round(delta[:,1]*s,5),return_inverse=True)[1].ravel()
    assert len(p)==181 and len(np.unique(levels))==6
    start=np.full(36,-1,int)
    book=t.reshape(-1,12)
    records=np.zeros((6,36,12))
    records[levels[ix.ravel()],sectors[ix.ravel()]]=book
    apex=t[levels[ix]==5][0]
    for h,code in zip(ix,m):
        a,b=sorted(set(sectors[h[levels[h]!=5]].tolist()))
        k=a if b==a+1 else b
        assert start[k] in (-1,code)
        start[k]=code
    assert (start>=0).all()
    edges=np.flatnonzero(np.roll(start,1)!=start)
    marks=sorted(set(range(0,36,2))|set(edges.tolist()))
    result=[];ids=[]
    for u,v in zip(marks,marks[1:]+marks[:1]):
        rows=records[[0,1,2,3,4]]
        for a,b in zip([0,1,2],[1,2,3]):
            x,y,z,w=rows[a,u],rows[a,v],rows[b,v],rows[b,u]
            result.extend([[x,y,z],[z,w,x]]);ids.extend([start[u]]*2)
        result.append([rows[3,u],rows[3,v],apex]);ids.append(start[u])
    r=np.array(result)
    if np.cross(r[0,1,:3]-r[0,0,:3],r[0,2,:3]-r[0,0,:3])@r[0,0,3:6]<0:r=r[:,::-1]
    return r,np.asarray(ids,np.int32)
def cover(t,m):
    # The upper and lower sections are unequal and partially recessed.
    # Use the clocked source vertices instead of fitting a circular body.
    # Keep the 24 samples at both seats, the nose and the widest section.
    p,ix=uniquep(t[:,:,:3])
    assert len(p)==264 and len(set(m))==1
    rings=p[:,2].argsort().reshape(11,24)
    a=p[rings]
    assert np.min(a[1:,:,2].min(1)-a[:-1,:,2].max(1))>.0003
    phase=np.arctan2(a[:,:,1]-1.472,a[:,:,0]-a[:,:,0].mean(1)[:,None])
    order=np.argsort((phase+.059)%math.tau,axis=1)
    rings=np.take_along_axis(rings,order,1)
    book=np.empty((len(p),12));book[ix.ravel()]=t.reshape(-1,12)
    reindex=np.arange(len(p))
    for j in [3,5,7]:
        reindex[rings[j]]=rings[j-1]
        assert np.max(np.linalg.norm(p[rings[j]]-p[rings[j-1]],axis=1))<.010
    e=reindex[ix]
    keep=(e!=e[:,[1,2,0]]).all(1)
    out=book[e[keep]]
    assert len(out)==336
    return out,m[keep]

def cut(key,t,m,simplify):
    if key=='Light_Wing' and len(t)==324:return dome(t,m)
    if key in ('Light_Wing','Light_White','Light_Form') and len(t)==280:
        z=lathe_fit(t,m)
        return z.sample(24 if key=='Light_Wing' else 18,[0,1,3,4,5])
    if key=='Fittings' and len(t)==240:
        return t,m
    if key=='Fittings' and len(t) in (480,1152) and set(m).intersection([44,46,47]):
        if len(t)==480:return cover(t,m)
        # Lock the two narrow boundaries in the housing. They seat the
        # lens at both ends of the separate luminous insert.
        p,i=uniquep(t[:,:,:3]);land=np.zeros(len(p),bool)
        land[i[(m==7)|(m==45)].ravel()]=True
        return simplify(t,m,685,lambda p:land,1)
    if key in ('Light_Bay','Light_Landing') and len(t)==56 and np.ptp(t[:,:,:3],axis=(0,1)).max()<.007:
        # Preserve the circular head separately from the narrow buried
        # stem. The bevel has a larger outer face than the dark drive.
        z=lathe_fit(t,m)
        if z:
            # Register the machined face to its own normal and ORM tile.
            # No change to the head positions or the lamp installation.
            first=(98,np.zeros(2));p=z.p[[0,-1]].copy()
            if key=='Light_Bay':
                p[0,1]=z.rmax*.94
                t,q=z.surface(p,8,[z.run[1]],False,[first,None],.28,half=(1,))
            else:
                p[0,1]=z.rmax*.93
                t,q=z.surface(p,6,[z.run[1]],False,[first,None],.26)
            a=t[q==98,:,:3]-z.c
            theta=math.fmod(z.c[0]*43.+z.c[2]*29.,math.pi)
            u=math.cos(theta)*z.u+math.sin(theta)*z.v
            v=np.cross(z.a,u)
            t[q==98,:,6:8]=np.stack([a@u,a@v],axis=2)*(3./p[0,1])
            return t,q
    if key=='Light_Landing':
        if len(t)==592:return simplify(t,m,88)
        if len(t)==1756:
            z=lathe_fit(t,m)
            return z.sample(32,[0,2,4,5,6,7,8,9,10,11,15,16,18,19,21],half=(0,2,18,19,21))
        if len(t)==56 and np.ptp(t[:,:,0])<.005:
            z=lathe_fit(t,m)
            first=z.caps[0];p=z.p[[0,-1]].copy()
            p[:,1]=z.rmax
            return z.surface(p,6,[z.run[1]],False,[first,None],.2)
        if len(t)==2280:
            # The rim sits against the inner metal rabbet. Preserve the
            # lens contour while spending samples across the prism ribs.
            return simplify(t,m,446,lambda p:abs(np.hypot(p[:,0],p[:,2]-.085)-.057)<.000001)
    if key=='VerticalFin' and len(t)==136:return lathe_fit(t,m).sample(24)
    if key=='VerticalFin' and len(t)==316:return lathe_fit(t,m).sample(24,[0,2,3,4,6,7])



