# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Close the gray sill from below along each station and the rearward step.

Use the unaltered longitudinal corner chains of the FS 36231 casting
in f2_canopy and tub_canopy_pedals. Down-facing returns meet the
up-facing tray underneath. No backface or material flag changes.
"""
import numpy as np

MAT='E3_shell_Paint_PBR'
STATIONS={'CockpitTub_Front':(-590,0),
          'Intercockpit_Bulkhead':(0,110,310,390),
          'CockpitTub_Rear':(-1040,370)}


def corners(v,n,t,sections,sign):
    # Reuse both chains right down to their floating point coordinate,
    # including the z=0 joint and the sloping portion of the bulkhead.
    ids=[]
    for z in sections:
        for x,d in ((421,-1),(457,1)):
            ok=(np.max(abs(v-[sign*x,-236,z]),axis=1)<.001)&(abs(n[:,0]-sign*d)<.001)
            assert ok.any(),(x,z,sign)
            ids.append(np.flatnonzero(ok)[0])
    i=np.arange(0,len(ids)-2,2)
    g=np.vstack((np.c_[i,i+1,i+2],np.c_[i+1,i+3,i+2]))
    if sign<0:
        g=g[:,[0,2,1]]
    return v[ids],np.tile([0.,-1.,0.],(len(ids),1)),t[ids],g


def apply(a,sheet,repack):
    from quadrants import Batch,join
    for name,sections in STATIONS.items():
        b=Batch(a,(name,MAT))
        pieces=[corners(b.v,b.n,b.t,sections,s) for s in (-1,1)]
        b.add(0,join(*pieces))
        b.end()


def verify(a):
    spans={}
    for name,sections in STATIONS.items():
        v,n,t,f=a.unpack((name,MAT))
        for s in (-1,1):
            p,nd,_,g=corners(v,n,t,sections,s)
            sel=(abs(v[:,1]+236.)<.001)&(n[:,1]<-.999)&(s*v[:,0]>=420.99)&(s*v[:,0]<=457.01)
            sel&=(v[:,2]>sections[0]-.001)&(v[:,2]<sections[-1]+.001)
            q=v[f[sel[f].all(1)]]
            # Require the exact down-facing triangles with all eight
            # rim joints, accounting for cyclic order after compaction.
            match=np.zeros((len(g),len(q)),bool)
            for j in range(3):
                match|=(np.roll(q,j,axis=1)[None]==p[g][:,None]).all((2,3))
            assert (match.sum(1)==1).all(),(name,s,len(g),len(q))
            r=q[match.any(0)]
            area=-np.cross(r[:,1]-r[:,0],r[:,2]-r[:,0])[:,1]*.5
            assert min(area)>0 and np.isclose(sum(area),36*(sections[-1]-sections[0]),rtol=1.e-6)
            spans[name+('_port' if s<0 else '_starboard')]=round(float(sum(area)),1)
    return dict(width_mm=36,downward_area_mm2=spans)
