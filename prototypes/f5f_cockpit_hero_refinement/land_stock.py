# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-2 fixed hardware. Re-index the land under a rolled lip.

Retain all exposed crests, wrench flats, spindle openings, buttons and
ampere marks. Use shorter intermediate courses at the base of the stem.
The die is defined by the local unwound hardware chart. Do not infer
a panel axis from absolute coordinates. Units are millimetres.
"""
from collections import Counter
import numpy as np
from generate import unit
from layout import intercom


def groups(v,f):
    parent=np.unique(v,axis=0,return_inverse=True)[1].reshape(-1)
    faces=parent[f]
    group=np.arange(parent.max()+1)
    while True:
        old=group.copy()
        np.minimum.at(group,faces,group[faces].min(1)[:,None])
        group=group[group]
        if np.array_equal(group,old):
            break
    return group[faces[:,0]]


def islands(v,f):
    labels=groups(v,f)
    for i,n in Counter(labels.tolist()).items():
        if n in (44,74):
            yield np.flatnonzero(labels==i)


def zip_sectors(m,n):
    # Bisect the angle to the opposite knot. Both strips share a
    # genuine edge when a sector ends on the same meridian.
    j=k=0
    while j<m or k<n:
        if (2*j+1)*n<=(2*k+1)*m:
            yield ((0,j),(0,j+1),(1,k))
            j+=1
        else:
            yield ((0,j),(1,k+1),(1,k))
            k+=1


def shoulder(block,f,rows):
    collar=len(rows)==74
    lo,hi=(1382.5,1712.5) if collar else (1020.5,1356.5)
    ids=np.unique(f[rows])
    u,v=block[ids,6:].T
    h=v.max()
    assert abs(u.max()-hi)<.001
    y=h-np.array([16.24,17.90,37.03]) if collar else np.array([1488.5,1452.6,1376.5])
    bands=[]
    knots=[6,12,12] if collar else [6,10,10]
    for count,z in zip(knots,y):
        use=ids[(abs(v-z)<.018)&(u>lo-.01)]
        s=np.rint((block[use,6]-lo)/(hi-lo)*count).astype(int)
        course=np.array([use[s==j][0] for j in range(count+1)])
        bands.append(block[course])
    bot,land,top=bands
    select=np.all((block[f[rows],6]>lo-.01)&(abs(block[f[rows],7]-y[1])<=.018),1)
    assert not select.any()
    change=rows[np.any((block[f[rows],6]>lo-.01)&(abs(block[f[rows],7]-y[1])<=.018),1)]
    assert len(change)==(42 if collar else 36)
    o=land[:-1,:3].mean(0)
    a=unit(land[0,:3]-o)
    axis=unit(top[:-1,:3].mean(0)-o)
    b=np.cross(axis,a)
    assert np.linalg.norm(unit(land[1,:3]-o)-(a*np.cos(2*np.pi/knots[1])+b*np.sin(2*np.pi/knots[1])))<.0002
    # Keep the bushing diameter. Match average width across the moulded
    # breaker neck. The outer ends of both dies retain all the original
    # measured support points, radii and end-cap normals.
    r=np.linalg.norm(land[0,:3]-o)
    assert abs(r-(5.955 if collar else 5.19))<.003
    if not collar:
        r+=.138
    middle_count=6  # align the foot with the six flats below
    t=np.linspace(0,2*np.pi,middle_count+1)
    radial=np.cos(t[:,None])*a+np.sin(t[:,None])*b
    middle=o+r*radial
    middle[-1]=middle[0]
    pts=[bot[:,:3],middle,top[:,:3]]
    out=[]
    for stage,m,n in ((0,6,middle_count),(1,middle_count,knots[2])):
        for tri in zip_sectors(m,n):
            mid=sum(j/(m if k==0 else n) for k,j in tri)/3
            sector=(np.floor(mid*6)+.5)*np.pi/3
            flat=a*np.cos(sector)+b*np.sin(sector)
            for k,i in tri:
                layer=stage+k
                frac=i/(m if k==0 else n)
                side=a*np.cos(2*np.pi*frac)+b*np.sin(2*np.pi*frac)
                if collar:
                    # Annular lip, incised thread barrel and outer mouth.
                    if stage==0:
                        normal=unit(axis+(-.09 if k else .062)*side)
                    else:
                        normal=unit(side+(-.062 if not k else .26)*axis)
                elif stage==0:
                    normal=unit(flat+(.61 if not k else 1.38)*axis)
                else:
                    normal=unit((r if not k else 4.65)*side+(.72 if not k else 1.63)*axis)
                if layer in (0,2):
                    # At each chart split choose the original custom
                    # normal belonging to this sector and this band.
                    x=pts[layer][i]
                    donors=block[ids[np.max(abs(block[ids,:3]-x),1)<.0001],3:6]
                    normal=donors[np.argmax(donors@normal)]
                uv=[lo+(hi-lo)*frac,land[0,7] if layer==1 else bands[layer][i,7]]
                out.append([*pts[layer][i],*normal,*uv])
    data=np.array(out).reshape(-1,3,8)
    q=data[:,:,:3]
    norm=unit(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    dot=(data[:,:,3:6]*norm[:,None]).sum(2)
    assert dot.min()>.19,(collar,dot.min())
    dt=np.diff(data[:,:,6:].astype('float16').astype(float),axis=1)
    assert np.linalg.det(dt).max()<-.8
    return change,data.reshape(-1,8)


def apply(a,sheet,repack):
    for seat in ('Pilot','Instructor'):
        key=seat+'_Panels','F2_hardware_Paint_PBR'
        v,n,t,f=a.unpack(key)
        block=np.c_[v,n,t]
        keep=np.ones(len(f),bool)
        added=[]
        gauges=Counter()
        for rows in islands(v,f):
            if seat=='Pilot' and intercom(v[f[rows]].reshape(-1,3),key[1]).any():
                continue
            change,data=shoulder(block,f,rows)
            keep[change]=False
            gauges[len(rows)]+=1
            added.append(data)
        points,indices=np.unique(np.vstack(added),axis=0,return_inverse=True)
        v,n,t=(np.vstack((x,y)) for x,y in zip((v,n,t),np.split(points,[3,6],axis=1)))
        extra=('F-2 hardware',len(block)+indices.reshape(-1,3))
        assert len(a.parts[key]['extras']['source_runs'])==1
        print('Lower courses',seat,dict(gauges),'recovered',int((~keep).sum()-len(extra[1])))
        repack(a,key,v,n,t,f,keep,extra)
