# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Seat the inward cross heads against the formed plates in both stations.
Millimetres in each glTF mesh. Recover the original driver clock and land
from the approved disk. A mix of outward and inward triangles could leave
a thin crescent or remove the head completely at the opaque backing test.
"""
import numpy as np
from generate import unit
from rail_support import DRIVE
from structure import SHELL, X, Y, Z


def bearings(node):
    if node=='Intercockpit_Bulkhead':
        for s in (-1,1):
            for x,y,z,r in [(163,-138,363.68,3.65),(164,-196,363.68,3.65),
                            (218,-163,1725.98,3.7),(382.6,-80,356.58,3.6)]:
                yield [s*x,y,z],-Z,r,8
    if node.startswith('CockpitTub'):
        rear=node.endswith('Rear')
        yield [429.78,-382,141],-X,3.,8
        yield [432.88,-420,-515] if rear else [432.88,-466,-452],-X,3.2,8
        for z in ([-325] if rear else [-283,-273]):
            yield [-434.78,-484,z],X,3.5,8
        if rear:
            for x,z in [(-1,-514),(-1,145),(1,145)]:
                yield [434.78*x,-285,z],-X*x,4.,10
        else:
            for s in (-1,1):
                yield [s*424.78,-249,342],-s*X,3.35,8
    if node in ('PilotCanopy_Frame','InstructorCanopy_Frame'):
        rear=node.startswith('Instructor')
        y=1 if rear else -169
        yield [404.78,y+1,-1151 if rear else -1243],-X,3.2,8
        for z in ([-1139,-1010] if rear else [-1220,-1091]):
            yield [412.78,y,z],-X,3.6,8
        for s in (-1,1):
            if rear:
                yield [406.58*s,.5,28.536],-s*X,3.65,8
                yield [169*s,-7,48.216],unit(np.array([0,.28,-1.])),3.8,8
            else:
                yield [309.897*s,36.514,-1316.96],unit(np.array([-.72429252*s,-.68949282,0.])),3.46,10
    if node in ('Pilot_Panels','Instructor_Panels'):
        rear=node.startswith('Instructor')
        for s in (-1,1):
            yield [88*s,-508,-683.78],Z,2.70,8
            for y,z in [(-821,-774),(-821,-642),(-677,-774),(-677,-656)]:
                # Side plates present their outside face to the boots.
                # Their previous poles were buried 0.22 mm into the case.
                yield [73.78*s,y,z],s*X,3.6,8
        yield [418,-525 if rear else -531,-679.78],Z,3.65,8
        if not rear:
            yield [280,-566,-683.78],Z,2.70,8


NODES=('Pilot_Panels','Instructor_Panels','CockpitTub_Front','CockpitTub_Rear',
       'Intercockpit_Bulkhead','PilotCanopy_Frame','InstructorCanopy_Frame')


def drive(src,pole,up,r,sectors):
    v,_,uv,f=src
    pick=(np.linalg.norm(v-pole,axis=1)<.002)&(np.linalg.norm(uv-DRIVE,axis=1)<.002)
    disk=f[pick[f].any(1)]
    ids=np.unique(disk)
    middle=ids[pick[ids]]
    pole=v[middle[0]]
    outer=ids[~pick[ids]]
    # The major axis is exactly the source clock. Recover the whole
    # outline even if only two neighbouring edge samples were available.
    ring=v[outer]-pole
    base=ring@up
    assert len(disk) and np.ptp(base)<.001,(pole,base)
    if base.mean()>0:
        pole=pole+2*base.mean()*up
    radius=ring-base[:,None]*up
    if abs(abs(pole[0])-406.58)<.002:
        # The frame was sheared with the rear arch. The crown is on
        # the side plane and must be round in that plane.
        radius[:,2]-=.28*radius[:,1]
    depth=abs(base.mean())
    assert .21<depth<.361 and abs(np.linalg.norm(radius,axis=1).min()-r)<.001
    e1=unit(radius[0])
    e2=np.cross(up,e1)
    angle=np.arange(sectors)*2*np.pi/sectors
    pts=np.cos(angle)[:,None]*e1+np.sin(angle)[:,None]*e2
    chart=uv[outer]-DRIVE
    shape=np.stack([radius@e1,radius@e2],axis=1)
    assert np.linalg.matrix_rank(shape)==2
    transform=np.linalg.lstsq(shape,chart,rcond=None)[0]
    # Two screws follow the angle of the rear bow, with a circular
    # pattern in the XY plane before the 0.28 slope is added.
    if abs(up[2])>.9 and abs(up[1])>.2:
        x=np.c_[r*np.cos(angle),-r*np.sin(angle)]
        radial=np.c_[x,x[:,1]*.28]
        radial-=up*((radial@up)[:,None])
        T=np.linalg.lstsq(ring[:,:2],chart,rcond=None)[0]
        uv=x@T
        rim=pole+np.c_[x,.22+x[:,1]*.28]
    else:
        radial=r*pts
        rim=pole-depth*up+radial
        uv=(radial@np.vstack((e1,e2)).T)@transform
    assert np.ptp(np.linalg.norm(uv,axis=1))<.01 and 109.<np.linalg.norm(uv[0])<111.01,(pole,uv)
    normals=unit(up+.22*radial/r**2)
    j=np.arange(1,sectors+1)
    faces=np.c_[j*0,j,np.roll(j,-1)]
    return np.vstack((np.r_[pole,up,DRIVE],np.c_[rim,normals,uv+DRIVE])),faces


def apply(a,sheet,repack):
    from finish import approved
    original=approved()
    for node in NODES:
        key=node,SHELL
        v,n,t,f=a.unpack(key)
        stock=original.unpack(key)
        rings=(np.linalg.norm(t-DRIVE,axis=1)<113)[f].all(1)
        runs=a.parts[key]['extras']['source_runs']
        assert len(runs)==1
        keep=np.ones(len(f),bool)
        add=[]
        faces=[]
        start=len(v)
        for p,up,r,num in bearings(node):
            block,tri=drive(stock,np.array(p),up,r,num)
            mask=rings&(np.linalg.norm(v-p,axis=1)<r+.65)[f].all(1)
            assert not (mask&~keep).any()
            keep[mask]=False
            add.append(block)
            faces.append(tri+start)
            start+=len(block)
        extra=np.vstack(add)
        patch=np.vstack(faces)
        repack(a,key,np.vstack((v,extra[:,:3])),np.vstack((n,extra[:,3:6])),
               np.vstack((t,extra[:,6:])),f,keep,(runs[0][0],patch))
        print('Restored faces',node,len(add),len(patch)-int((~keep).sum()))
