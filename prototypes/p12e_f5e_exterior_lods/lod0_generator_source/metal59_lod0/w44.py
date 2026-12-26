# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fair the forward LEX only. NASA CR-158936 figure 110 measures the 32°
leading cut from the spanwise line. Preserve the outer generator through
(1.2,7.07) and (1.4,8.16), the D lip, stations, control gaps and wing.
"""
from data49 import *
import math
sweep=math.tan(math.radians(32.))
outer=(8.16-7.07)/.20
d0=6.405
x0=.870
corner=(d0-7.07+outer*1.2-sweep*x0)/(outer-sweep)
knee=d0+(corner-x0)*sweep
def toe_drop(d):
    # Relative to the height of the mouth, the point lies in the lower
    # fifth on the side views. Drop out fully before the fixed cuff.
    u=np.clip((d-6.47)/(7.855-6.47),0.,1.)
    return .078*(1.-u)**2*(1.+2*u)
def lex(r,m):
    x,z,d=r[:,:,:3].transpose(2,0,1)
    X=abs(x);D=d+7.3405
    prev=r[:,:,:3].copy()
    # The first sampled row inside the cowl does not move. At and beyond
    # the existing elbow the added wedge goes to exactly zero.
    for old,new in [(.905,.905),(1.0525,corner)]:
        old_le=6.1+(.97/.48)*(old-.72)
        new_le=d0+sweep*(new-x0)
        mask=(abs(X-old)<.00001)&(D<7.71)
        h=np.clip((D[mask]-old_le-.051)/(7.71-old_le-.051),0,1)
        weight=(1.-h)**2*(1+2*h)
        x[mask]+=np.sign(x[mask])*(new-old)*weight
        d[mask]+=(new_le-old_le)*weight
    # Set the leading wedge deeper into the narrowing lower cheek as it
    # comes down. Keep the outer plan, upper pivot, root and hinges fixed.
    D=d+7.3405
    fall=toe_drop(D)
    z-=fall
    v=np.clip((.905-abs(x))/.040,0,1)
    lap=np.interp(D,[6.405,6.44,6.51,6.66,6.81,7.117,7.29,7.44,7.58,7.72,7.855],
                   [.008,.011,.015,.0255,.027,.026,.019,.012,.006,.001,0])
    x-=np.sign(x)*v*v*(3-2*v)*lap
    # Keep true metric registration with the chart. Fixed seam and wear
    # stay in aircraft coordinates including at the intake-side joint.
    moved=np.linalg.norm(r[:,:,:3]-prev,axis=2)>1.e-8
    select=moved&np.isin(m[:,None],[22,78,79])
    r[:,:,6][select]=(32+(d[select]+7.3405-6.)*850)/4096
    r[:,:,7][select]=(52+(np.abs(x[select])-.7)*1230)/4096
    # Angle-weight the changed surfaces. Transfer the rotation of the
    # shading frame, leaving the actual lip crease and caps distinct.
    def face(p):
        a,b,c=p.transpose(1,0,2)
        return normalize(np.cross(b-a,c-a))
    p=r[:,:,:3]
    n=r[:,:,3:6]
    orig=face(prev);now=face(p)
    _,idx=np.unique(np.round(np.c_[prev.reshape(-1,3),n.reshape(-1,3)],6),axis=0,return_inverse=True)
    idx=idx.reshape(-1,3)
    def weighted(p,f):
        e1=normalize(p[:,[1,2,0]]-p)
        e2=normalize(p[:,[2,0,1]]-p)
        angle=np.arccos(np.clip((e1*e2).sum(2),-1,1))
        v=np.zeros((idx.max()+1,3))
        np.add.at(v,idx,angle[:,:,None]*f[:,None])
        return normalize(v)[idx]
    diff=weighted(p,now)-weighted(prev,orig)
    n[:]=normalize(n+diff)
    used=moved.any(1)
    print('W44',round(corner,6),round(knee,6),'tri',int(used.sum()),'min normal',
        round(float((n[used]*now[used,None]).sum(2).min()),4))
    return r

