# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Terminate wing seams on each reduced leaf and along the fixed root."""
from data49 import *
from functools import lru_cache

def onchart(x,d):
    return 32+(d-6)*850,52+(x-.7)*1230

def plan(uv):
    return (np.asarray(uv)[...,[1,0]]-[52.,32.])/[1230.,850.]+[.7,6.]

@lru_cache(None)
def outline(part,face,hand):
    with np.load(scratch/'formed'/(part+'_'+hand+'.npz')) as table:
        x,m=table['r'],table['m']
    return plan(x[m==78 if face else np.isin(m,[22,79]),:,6:8]*4096)

def ends(tri,p,b):
    a=tri.reshape(-1,2)
    v=(np.roll(tri,-1,axis=1)-tri).reshape(-1,2)
    d=(b-p)/np.linalg.norm(b-p)
    mat=np.stack([np.broadcast_to(d,a.shape),-v],1)
    ok=abs(np.linalg.det(mat))>1.e-10
    t,z=np.einsum('ij,ijk->ik',a[ok]-p,np.linalg.inv(mat[ok])).T
    cross=(z>-.00001)&(z<1.00001)
    return np.array([t[cross].min(),t[cross].max()])

def wing(p,path,pitch,off,width,radius):
    if not width or not pitch:return False
    trace=plan(path)
    x,d=trace[0]
    leaf='WingBox'
    root=False;tip=False
    if np.isclose(x,.84) or np.isclose(x,.847):
        name='cuff join'
        root=True
    elif np.isclose(x,.845):
        name='forward spar' if d<9. else 'rear spar'
        root=not (p.low and d>9.)
        tip=True
    elif np.isclose(x,1.44) and trace[-1,0]>3.8:
        name='leading cuff'
        tip=True
    elif np.isclose(d,10.095):
        leaf='TrailingEdgeFlap' if x<1. else 'Aileron'
        name=leaf+' joint'
        root=tip=True
    else:return False
    hands='LR' if p.low else ('R' if p.rh else 'L')
    outlines=[outline(leaf,p.low,h) for h in hands]
    extension=not p.low and name in ('forward spar','rear spar')
    # Keep the original seam stations and pitch on the entire fixed wing.
    # Continue only the two inboard ends over the new 32-face scarf.
    if extension:
        assert all(np.max(q[-32:,:,0])<.85 and np.min(q[-32:,:,1])>7.22 for q in outlines)
        extended=min(ends(q,*trace[:2])[0] for q in outlines)
        outlines=[q[:-32] for q in outlines]
    cuts=np.array([ends(q,*trace[:2]) for q in outlines])
    if root:
        assert np.ptp(cuts[:,0])<.0006
        start=np.min(cuts[:,0])
        assert -.130<start<=0.
        trace[0]+=(trace[1]-trace[0])/np.linalg.norm(trace[1]-trace[0])*start
    if tip:
        assert np.ptp(cuts[:,1])<.0006
        trace[-1]=trace[0]+(trace[-1]-trace[0])/np.linalg.norm(trace[-1]-trace[0])*(np.max(cuts[:,1])-(start if root else 0.))
    pts=[onchart(*row) for row in trace]
    p.line(pts,0,w=width)
    if extension:
        extra=start-extended
        assert 0.<extra<.078
        v=(trace[1]-trace[0])/np.linalg.norm(trace[1]-trace[0])
        continued=trace[0]-v*extra
        branch=[onchart(*continued),pts[0]]
        p.line(branch,0,w=width)
        p.audit.append(dict(part=name+' root return',perimeter=branch,length_mm=extra*1000.))
    # One pitch along the dogleg, with no paired heads at the break.
    steps=np.diff(trace,axis=0)
    lengths=np.linalg.norm(steps,axis=1)
    total=lengths.sum()
    n=int(round(total*850./pitch))
    heads=[]
    if extension:
        step=total/n
        for dist in np.arange(step*.5,extra-.005,step):
            q=trace[0]-v*dist+np.array([v[1],-v[0]])*off/850.
            u1,v1=onchart(*q)
            if p.room[int(v1),int(u1)]:p.head(u1,v1,radius)
    for mark in (np.arange(n)+.5)*(total/n):
        k=np.searchsorted(lengths.cumsum(),mark)
        uv=steps[k]/lengths[k]
        q=trace[k]+uv*(mark-lengths[:k].sum())+np.array([uv[1],-uv[0]])*off/850.
        # The rear spar intersects the open wheel bay on the lower face.
        # Omit hidden heads instead of transferring them to the door.
        if p.low and name=='rear spar' and q[0]<1.744:continue
        if p.low and name=='forward spar' and np.linalg.norm(q-[3.69,9.819])<.034:continue
        if name in ('forward spar','rear spar','leading cuff') and abs(q[0]-3.855)<.005:continue
        heads.append(onchart(*q))
        p.head(*heads[-1],radius)
    p.audit.append(dict(part=name,leaf=leaf,perimeter=pts,heads=heads,
                        pitch_mm=total*1000/n,ends_mm=(cuts*1000).tolist()))
    return True
