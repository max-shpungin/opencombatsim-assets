# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Keep the left grip button and retainer round at their common shoulder."""
import numpy as np
from turning import solid, endcap


def port(face):
    v,n,t,f=face
    return v[:,::-1]*[-1,1,1],n[:,::-1]*[-1,1,1],t,f


def apply(a,sheet,repack):
    # The original ends had five samples on the flat and eleven on
    # the next course. Retain the established diameters and stroke.
    origin=np.zeros(3)
    chart=np.array([1102,10])
    stem=solid([16,16,16,16],[(6.53,-2.75,0.),(6.53,3.26,14.),
              (6.,4.10,53.),(4.60,4.65,86.)],origin,chart)
    end=endcap(endcap(stem,16,chart),16,chart,back=True)
    p,m,u,j=port(end)
    # The sleeve continues under the face into a 16-sided receiver.
    # Match its corners exactly. Maintain a circumferential clearance
    # even at the flat of the least favourable polygon.
    assert 6.85*np.cos(np.pi/16)-6.53>.18 and 4.91-2.75-1.8>.35
    rim=solid([32,24,24,16],[(9.40,0.,16.),(8.85,2.42,60.),
              (6.85,2.42,119.),(6.85,0.,180.)],origin,[882,182])
    q,h,w,g=port(rim)
    buttons=[]
    for prefix in ('','Rear_'):
        key=prefix+'ThrottleLever_L','F2_Finishes'
        button=prefix+'ThrottleLeft_MissileUncageSw',key[1]
        item=next(e for e in a.doc['nodes'] if e.get('name')==button[0])
        assert item['extras']['ocs_travel_mm']==1.8
        o=np.array(item['translation'])*1000
        v,n,t,f=a.unpack(key)
        runs=a.parts[key]['extras']['source_runs']
        pick=np.repeat([k=='Turned nickel' for k,c in runs],[c for k,c in runs])
        assert pick.sum()==96
        original=np.unique(v[f[pick].ravel()],axis=0)
        dst=q+o
        gap=np.linalg.norm(dst[:,None]-original[None],axis=2)
        keep=gap.min(1)<.001
        # The outer flange bears against the planar grip, independent
        # of the internal 16-sided guide. Add a midpoint on every land.
        assert keep[:32].sum()==16 and keep[-16:].all()
        dst[keep]=original[gap[keep].argmin(1)]
        repack(a,key,np.vstack((v,dst)),np.vstack((n,h)),np.vstack((t,w)),
               f,~pick,('Turned nickel',g+len(v)))
        buttons.append(button)
    # Both instances share a single stream in the source assembly.
    assert a.parts[buttons[0]]['attributes']==a.parts[buttons[1]]['attributes']
    assert a.parts[buttons[0]]['indices']==a.parts[buttons[1]]['indices']
    for key in buttons:
        row,=a.parts[key]['extras']['source_runs']
        row[1]=len(j)
    a.put(buttons[0],p,m,u,j)
