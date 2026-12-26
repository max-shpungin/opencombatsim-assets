# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Return the leading line of the inlet to a swept diagonal in plan.
Retain the rounded outer wall, rolled sheet and the entire splitter installation.
"""
from data49 import *
def ramp(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)
def offset(x,y,d):
    # Keep the splitter leading edge. Across the lip, remove
    # the compound sweep but keep a small radius on both ends. Fade into
    # the original barrel with zero first derivative at the joins.
    u=np.clip((abs(x)-.513)/.367,0.,1.)
    b=.292*(u**1.065-u**2.38)*ramp(u/.021)
    h=(1.391-y)/.268
    b-=.028*h*np.maximum(0.,1.-h*h)**1.6*ramp((u-.44)/.46)
    return b*ramp((6.86-d)/.52)
def sweep(t):
    p=t[:,:,:3]+[0.,0.,7.3405]
    x,y,d=p.transpose(2,0,1)
    q=offset(x,y,d)
    h=1.e-6
    dx=(offset(x+h,y,d)-offset(x-h,y,d))/(2*h)
    dy=(offset(x,y+h,d)-offset(x,y-h,d))/(2*h)
    dz=(offset(x,y,d+h)-offset(x,y,d-h))/(2*h)
    assert dz.min()>-.76
    mask=(abs(dx)+abs(dy)+abs(dz))>0
    v=t[:,:,3:6].copy()
    v[:,:,2]/=1.+dz
    v[:,:,0]-=v[:,:,2]*dx
    v[:,:,1]-=v[:,:,2]*dy
    t[mask,3:6]=normalize(v[mask])
    t[:,:,2]+=q
    return t


def lower_return(t):
    # Recess the lower web into the boundary-layer passage. A horizontal
    # shelf across the front of the gap reads as a spike below the intake.
    # Stay clear of the wall and stand-offs. No change to the upper land.
    p=t[:,:,:3]+[0.,0.,7.3405]
    x,y,d=p.transpose(2,0,1)
    def retract(a,b,q):
        return .234*ramp((.495-abs(a))/.186)*ramp((6.85-q)/.72)*ramp((1.55-b)/.36)
    v=t[:,:,3:6]
    h=.00001
    v[:,:,2]/=1.+(retract(x,y,d+h)-retract(x,y,d-h))/(2*h)
    v[:,:,0]-=v[:,:,2]*(retract(x+h,y,d)-retract(x-h,y,d))/(2*h)
    v[:,:,1]-=v[:,:,2]*(retract(x,y+h,d)-retract(x,y-h,d))/(2*h)
    v[:]=normalize(v)
    t[:,:,2]+=retract(x,y,d)
    # The buried end of the return has a separate, formed face.
    cap=(d.max(1)<6.17)&(t[:,:,5].mean(1)<-.78)
    q=t[cap,:,:3]
    v[cap]=normalize(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))[:,None]
    return t
def saddle(t,m):
    # The two overlapping returns immediately ahead of each lamp have
    # independent topology. Match the local normal field across the lap,
    # fading back into the cheek at the ends and into the belly at the foot.
    # Do not blend into the raised outboard lip or the vertical splitter.
    x,z,d=t[:,:,:3].transpose(2,0,1)
    u=abs(x);d=d+7.3405
    use=np.isin(m,[9,77])[:,None]&(u>.14)&(u<.618)&(d>6.49)&(d<7.32)&(z<1.17)&(t[:,:,4]<-.32)
    u,u0,d,z=u[use],x[use],d[use],z[use]
    ns=t[use,3:6]
    height=np.interp(u,[.15,.182,.25,.312,.40,.47,.53],[1.112,1.108,1.09,1.079,1.073,1.074,1.075])
    depth=np.interp(u,[.15,.21,.25,.31,.40,.49,.515,.56],[6.528,6.75,6.846,6.95,7.047,7.14,7.197,7.225])
    weight=ramp((u-.154)/.105)
    weight*=ramp((.267-abs(d-depth))/.14)*ramp((.09-abs(z-height))/.049)
    slope=np.interp(u,[.18,.26,.35,.455,.508,.56,.6171],[.062,.103,.167,.19,.147,.129,.119])
    aft=-np.interp(u,[.18,.26,.365,.405,.47,.545,.6171],[.165,.195,.213,.177,.117,.045,-.0124])
    aim=normalize(np.stack([np.sign(u0)*slope,-np.ones_like(z),aft],axis=1))
    t[use,3:6]=normalize(ns+weight[:,None]*(aim-ns))
    # The lowest point on the inner duct radius is also on the turned
    # wall. Retain that break and continue the reflected lower skin across
    # the two separately triangulated sheets. Avoid a diagonal highlight
    # extending from the wall vertex to the next duct ring.
    xyz=t[:,:,:3]
    n=normalize(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]))
    x,y,d=xyz.transpose(2,0,1)
    u=abs(x);d=d+7.3405
    ring=(n[:,1]<-.84)[:,None]&(m==77)[:,None]&(u>.43)&(u<.59)&(d>6.20)&(d<7.21)&(y<1.15)
    a=u[ring];s=d[ring]
    w=ramp((a-.436)/.069)*ramp((.588-a)/.052)*ramp((s-6.22)/.084)
    slope=np.interp(s,[6.20,6.39,6.54,6.87,7.2],[.011,.017,.028,.071,.142])
    dz=np.interp(s,[6.20,6.38,6.56,6.89,7.2],[-.021,-.046,-.067,-.061,-.033])
    wanted=normalize(np.stack([np.sign(x[ring])*slope,-np.ones_like(a),dz],axis=1))
    t[ring,3:6]=normalize((1-w[:,None])*t[ring,3:6]+w[:,None]*wanted)
    return t

