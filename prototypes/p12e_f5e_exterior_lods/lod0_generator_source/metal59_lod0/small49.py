# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Turned fittings. Preserve actual bores, caps, button relief and slot direction."""
from lathe49 import *
def boss(z,count,ix,code,bead):
    # Source X is the outer screw direction on the right. Keep the
    # cap UV projection stable as the moving rail lifts.
    forward=z.c[0]>0
    s=int(forward)
    caps=[None,None]
    caps[s]=(code,np.zeros(2))
    p=z.p[ix]
    bands=[z.run[i] for i in ix[:-1]]
    t,m=z.surface(p,count,bands,False,caps,bead)
    end=p[-s,1]
    a=t[m==code,:,:3]-z.c
    v=normalize(np.cross(z.a,np.array([0,1.,0])))
    u=normalize(np.cross(v,z.a))
    angle=math.fmod(abs(z.c[2]*72+z.c[1]*103),math.pi)
    if code==85:angle=0.
    c=math.cos(angle);s=math.sin(angle)
    t[m==code,:,6:8]=np.stack([a@(u*c+v*s),a@(v*c-u*s)],axis=2)/(2*end)+.5
    return t,m

def trim(key,t,m,simplify):
    if key=='Canopy' and len(t)==156:
        z=lathe_fit(t,m)
        if z:
            return boss(z,10,[0,3],84,.17)
    if key=='Canopy' and len(t)==56 and 7 in m:
        z=lathe_fit(t,m)
        if z and abs(z.a[0])>.5:return boss(z,9,[0,2],86,.23)
    if key=='AftDeck':
        if len(t)==156:
            z=lathe_fit(t,m)
            if z and abs(z.a[0])>.98 and abs(z.c[0])<.151:
                count=12 if z.rmax>.020 else 10 if z.rmax>.013 else 8
                ix=[0,2,4] if count<11 else ([0,2,3,4] if z.c[0]>0 else [0,1,2,4])
                return boss(z,count,ix,85,.17)
        if len(t)==384 and t[:,:,1].max()>2.15:
            # Keep the aperture concentric where the lift brace crosses it.
            x,p=uniquep(t[:,:,:3])
            def edge(q):
                r=np.hypot(q[:,1]-2.138,q[:,2]+1.33)
                ids=np.flatnonzero((r>.021)&(r<.033))
                seq=np.arctan2(q[ids,1]-2.138,q[ids,2]+1.33)
                out=np.zeros(len(q),bool);out[ids[seq.argsort()[::4]]]=True
                return out
            return simplify(t,m,94,edge,1,.0012)
