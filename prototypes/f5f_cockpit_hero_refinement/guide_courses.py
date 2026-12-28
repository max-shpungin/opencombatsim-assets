# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Preserve the working surfaces of the rudder axles and cam stack.

The broad hidden flanks under each pedal have a lower sample density
than the tread. The chute's nested guides turn on aligned sections
except at the cam, which must clear the full worst-case chord.
"""
import numpy as np
import yoke
from turning import solid

GUIDES=('DragChute_T_Handle','Chute_Guide_1_1','Chute_Guide_1_2',
        'DragChute_Cam','Chute_Guide_2_1','Chute_Guide_2_2')
K=12


def guide(j):
    # Match the axial profile and the two materials in f2_emergency.
    r=5-.46*j
    a=.5+.13*j-15
    b=31.22+.52*j-15
    roll=np.degrees(np.arctan2(.31,.18))
    p,n,t,f=solid(K,[(r,a,0),(r,b-.18,roll/2),(r-.31,b,roll)],
                  np.zeros(3),[142,10])
    q,m,u,g=solid(K,[(r-.31,b,180),(r-.31,a,180)],np.zeros(3),[1642,10])
    assert np.array_equal(p[-K:],q[:K])
    return np.vstack((p,q)),np.vstack((n,m)),np.vstack((t,u)),np.vstack((f,g+len(p)))


def guides(a):
    from relief_backs import family
    keys=family(a,[pre+s for pre in ('','Rear_') for s in GUIDES],'F2_Finishes')
    for i,key in enumerate(keys):
        v,n,t,f=a.unpack(key)
        assert len(f)==96
        turn=guide(i%6)
        assert np.max(abs(turn[0].min(0)-v.min(0)))<.001
        assert np.max(abs(turn[0].max(0)-v.max(0)))<.001
        metal,black=a.parts[key]['extras']['source_runs']
        assert metal[1]==64 and black[1]==32
        metal[1],black[1]=4*K,2*K
        a.put(key,*turn)


def verify(a):
    # The first two pairs translate at the same clock position.
    # All other clearances are lower bounds for a full revolution.
    gap=[]
    for pre in ('','Rear_'):
        for j,name in enumerate(GUIDES):
            v,n,t,f=a.unpack((pre+name,'F2_Finishes'))
            assert len(f)==6*K
            p=np.unique(v[(n[:,0]*v[:,0]+n[:,1]*v[:,1])<-1,:2],axis=0)
            assert len(p)==K
            r=5-.46*j-.31
            assert np.max(abs(np.linalg.norm(p,axis=1)-r))<.001
            inner=r-.15
            gap.append(.15*np.cos(np.pi/K) if j<2 else r*np.cos(np.pi/K)-inner)
    assert min(gap)>.021
    return dict(guides=len(gap),full_cam_min_radial_mm=round(float(min(gap)),6))


def cranks(a,repack):
    # Retain the four bearing centres, both stubs and the lower webs.
    # Fifteen meridians through 320 degrees, eight at the hidden bosses.
    p,d,uv,patch=yoke.casting(15,8)
    for seat in ('Front','Rear'):
        for side in ('l','r'):
            key='Rudder_'+seat+'_'+side,yoke.MAT
            v,n,t,f=a.unpack(key)
            use=((t[:,1]>1470)&(t[:,1]<2033)&(t[:,0]>774)&(t[:,0]<890)
                 &(abs(v[:,0])>72)&(abs(v[:,0])<90))[f].all(1)
            assert use.sum()==540,use.sum()
            row,=a.parts[key]['extras']['source_runs']
            repack(a,key,np.vstack((v,p)),np.vstack((n,d)),np.vstack((t,uv)),
                   f,~use,(row[0],len(v)+patch))


def apply(a,sheet,repack):
    cranks(a,repack)
    guides(a)
