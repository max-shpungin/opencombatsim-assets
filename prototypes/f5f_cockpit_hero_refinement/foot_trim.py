# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Front and rear pedal bay dress plates and the outward faces behind the rear canopy."""
import numpy as np
from structure import rfu,SHELL
from sill_fit import bodies
from finish import refresh


def apply(a,sheet,repack):
    import static_interior,backs
    for node,d in (('CockpitTub_Front',1072),('CockpitTub_Rear',1022)):
        key=node,SHELL
        v,n,t,f=a.unpack(key)
        ids,count,lo,hi=bodies(rfu(v),f)
        # Vertical strips, cross-strips and their screw heads. Retain the
        # unbroken inner skin so there is no daylight past the rudder bars.
        grid=(lo[:,1]>=d-14.5)&(hi[:,1]<=d+.05)&(lo[:,1]<d-1)
        assert grid.sum()==21,(node,grid.sum())
        print(node,'pedal grid',count[grid].sum(),flush=True)
        repack(a,key,v,n,t,f,~grid[ids])
        refresh(a)
    # Keep both light stops at x=457 and the complete inward faces of
    # the rocker well. Restrict to outward planes past the mirror envelope.
    eyes=static_interior.origins(a)
    key='Intercockpit_Bulkhead',SHELL
    v,n,t,f=a.unpack(key)
    tri=v[f]
    x,y,z=tri.transpose(2,0,1)
    normals=backs.normals(tri)
    mask=(abs(x).min(1)>=429.9)&(z.min(1)>1700)&(y.max(1)<-90)
    mask&=(normals[:,0]*np.sign(x[:,0])>.995)
    assert mask.any() and np.max(eyes@normals[mask].T-(tri[mask,0]*normals[mask]).sum(1)) < -1
    print('External rear faces',mask.sum(),len(eyes),'origins',flush=True)
    repack(a,key,v,n,t,f,~mask)
