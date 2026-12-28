# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fit the twelve lower inspection covers on the F-2 console webs.

Local glTF millimetres. The press line on the existing sheet tile reaches
54 pixels into the land. Leave 17.5 mm from each outer edge to the screw
axis, including the 3 mm rolled return. Keep the 7.2 mm head diameter.
"""
import numpy as np
from generate import unit


# Centre height, aft coordinate and height of the three 175 mm pressings
# in f2_console.frames. The shortest has a diffuser at its forward foot.
COVERS=((-714,78,170),(-724,-155,164),(-748,-392,128))
DRIVE=np.array([1928.,696.])


def lower_corner(v,t,pole,rim,side):
    # Both aft lower corners were wound into the web. Form their complete
    # eight-sector crowns before the backing cut, preserving the clocked
    # driver even when replaying a previously trimmed export.
    theta=np.arange(8)*np.pi/4
    ring=np.c_[np.cos(theta),np.sin(theta)]
    dy,dz=(v[rim,1:]-v[pole,1:]).T
    clock=np.rint(np.arctan2(dz,dy)*4/np.pi).astype(int)%8
    assert np.max(abs(3.6*ring[clock]-np.c_[dy,dz]))<.001
    # The original cross-drive tile reverses the vertical axis.
    transform=np.linalg.lstsq(ring[clock],t[rim]-DRIVE,rcond=None)[0]
    uv=DRIVE+ring@transform
    assert np.linalg.det(transform)<0 and np.max(abs(uv[clock]-t[rim]))<.001
    uv[clock]=t[rim]
    p=np.c_[np.full(8,v[rim[0],0]),v[pole,1:]+3.6*ring]
    n=unit(np.c_[np.full(8,-side*3.6),.22*ring])
    return np.vstack([np.r_[v[pole],-side,0,0,DRIVE],np.c_[p,n,uv]])


def apply(a,sheet,repack):
    for station in ('Front','Rear'):
        key='CockpitTub_'+station,'E3_shell_Paint_PBR'
        v,n,t,f=a.unpack(key)
        keep=np.ones(len(f),bool)
        poles=np.flatnonzero((abs(abs(v[:,0])-285.655)<.001)&
                             (np.linalg.norm(t-DRIVE,axis=1)<.001))
        assert len(poles)==24
        blocks=[]
        faces=[]
        for side in (-1,1):
            for y,z,h in COVERS:
                for up in (-1,1):
                    for aft in (-1,1):
                        ref=[side*285.655,y+up*(h/2-15),z+aft*73]
                        i,=poles[np.linalg.norm(v[poles]-ref,axis=1)<.001]
                        use=(f==i).any(1)
                        ids=np.unique(f[use])
                        rim=ids[ids!=i]
                        assert not np.isin(ids,f[~use]).any()
                        assert np.max(abs(v[rim,0]-side*285.875))<.001
                        v[ids,1:]-=[up*2.5,aft*3.]
                        if n[i,0]*side<0:
                            assert use.sum()==8 and len(rim)==8
                            continue
                        assert z==78 and up==-1 and aft==1
                        keep[use]=False
                        base=len(v)+9*len(blocks)
                        blocks.append(lower_corner(v,t,i,rim,side))
                        j=np.arange(1,9)
                        faces.append(base+np.c_[np.zeros(8,int),j,np.roll(j,side)])
        assert len(blocks)==2
        extra=np.vstack(blocks)
        run,=a.parts[key]['extras']['source_runs']
        repack(a,key,np.vstack([v,extra[:,:3]]),np.vstack([n,extra[:,3:6]]),
               np.vstack([t,extra[:,6:]]),f,keep,(run[0],np.vstack(faces)))
