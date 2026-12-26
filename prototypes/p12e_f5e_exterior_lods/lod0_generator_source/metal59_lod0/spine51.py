# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D01. Carry the dorsal spine down to the fin, clear of the intact intake shoulders."""
from cabin50 import *
# Finish the descent in the fillet instead of levelling the top over the port.
# The first and final constraints protect the aerial shoe and rudder clearance.
stations=[6941.,7200.,7400.,8200.,9200.,9400.,10000.,10200.,10445.,11200.,11440.,12280.,12520.,13200.]
fall=PchipInterpolator(stations,[0.,3.4,6.5,15.,40.,45.,51.,59.,73.,85.,82.,56.,44.,0.])
crown=PchipInterpolator(stations,[2456.,2440.,2426.,2360.,2294.,2280.,2230.,2220.,2214.,2200.,2193.,2156.,2139.,2085.])
def change(y,d,tail):
    s=np.clip(d,stations[0],stations[-1])
    delta=fall(s)
    if tail:
        # Local fin root only. Carry the leading fillet down with the crown.
        return -delta*(1-ease((y-2260.)/555.))*(1-ease((d-11440.)/1350.))
    # Vertical compression above the crease. The fold and the entire tube,
    # including its lamp seat, recesses and deck, never move.
    f=(y-1986.)/(crown(s)-1986.)
    return -delta*ease(f)
def apply(folder):
    for name in ('Airframe','VerticalFin'):
        path=folder/(name+'.npz')
        f=np.load(path);t,m=f['r'],f['m']
        p=t[:,:,:3]*1000+base
        x,y,d=np.moveaxis(p,-1,0)
        local=(d>stations[0])&(d<stations[-1])&np.isin(m[:,None],[9,77])&(y>1986.)
        if name=='VerticalFin':local&=(d<12790.)&(y<2815.)
        y=y[local];d=d[local]
        def offset(h,u):return change(h,u,name=='VerticalFin')
        delta=offset(y,d)
        dy=1+(offset(y+.2,d)-offset(y-.2,d))/.4
        dz=(offset(y,d+.2)-offset(y,d-.2))/.4
        assert dy.min()>.31
        # Inverse-transpose through the analytic deformation. Keep the
        # original split normals and UVs at every authored join.
        ns=t[local,3:6]
        ns[:,1]/=dy
        ns[:,2]-=dz*ns[:,1]
        t[local,3:6]=normalize(ns)
        t[local,1]+=delta*.001
        np.savez(path,r=t,m=m)
        print(name,'dorsal envelope',delta.min(),delta.max(),dy.min())
