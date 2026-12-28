# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors


"""Sampling of free curves on the unmarked F-2 palm castings.

Keep every material break, crease, shaft seat and mounting face in place.
Constrain each shallow contraction to less than 0.12 mm. A point on an
open rim, the silhouette extrema or a registration stays untouched.
"""
import numpy as np
from rebalance import budget
from layout import intercom

ALLOY='FS_36440_LIGHT_AIRCRAFT_GRAY_CAST_ALUMINUM'
PALM='Palm casting enamel'


def apply(a,sheet,repack):
    for node in ('Pilot_Panels','Instructor_Panels','ThrottleLever_R','Rear_ThrottleLever_R'):
        key=node,'F2_Finishes'
        v,n,t,f=a.unpack(key)
        spec=a.parts[key]['extras']['source_runs']
        run=np.repeat([k for k,l in spec],[l for k,l in spec])
        palm=node.endswith('_Panels')
        metal=PALM if palm else ALLOY
        preserve=np.zeros(len(v),bool)
        preserve[np.unique(f[run!=metal])]=True
        if palm:
            # Keep the end of the hand controller and the marked front.
            preserve|=np.linalg.norm(v-[-356.4,-479.4,-200.738],axis=1)<15.
            preserve|=intercom(v,key[1])
        else:
            # The inboard face carries the two microswitches and the
            # press button. Keep it, and both inner mating faces.
            preserve|=(v[:,0]>18)|(v[:,0]<-18.8)|(v[:,1]<51)
        p=f[run==metal]
        preserve[p.ravel()[v[p.ravel()].argmax(0)]]=True
        preserve[p.ravel()[v[p.ravel()].argmin(0)]]=True
        swatch=t[:,1]<202
        weld=np.unique(v,axis=0)
        keep=np.ones(len(f),bool)
        peak=0.
        for loss,cut,old,new,dst in budget(v,n,t,f,.119,swatch,preserve):
            if loss>=.12 or preserve[new].any():
                continue
            assert np.all(run[cut]==metal) and not preserve[old].any()
            v[old]=weld[dst]
            n[old]=n[new]
            move=~swatch[old]
            t[old[move]]=t[new[move]]
            keep[cut]=False
            peak=max(peak,float(loss))
        if not keep.all():
            repack(a,key,v,n,t,f,keep)
        print('Free arc',node,'maximum error score',round(peak,5),'saved',int((~keep).sum()))
