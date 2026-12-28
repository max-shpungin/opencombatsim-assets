# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Right throttle contacts. Estimated cutter radii from owner view 05, local mm."""
import numpy as np
from generate import unit

MAT='F2_Finishes'


def surface(points,faces,levels):
    # Use the existing black oxide response in detail.levers. Index the
    # vertices into that strip with a non-collinear residue per triangle.
    v=np.asarray(points)
    f=np.asarray(faces)
    p=v[f]
    normals=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    n=np.zeros_like(v)
    for j in range(3):
        d=unit(p[:,j-1]-p[:,j])
        e=unit(p[:,(j+1)%3]-p[:,j])
        angle=np.arccos(np.clip((d*e).sum(1),-1,1))
        np.add.at(n,f[:,j],angle[:,None]*normals)
    n=unit(n)
    # Split sharp folds at the back of the casting and the socket floor.
    split=(n[f]*normals[:,None]).sum(2)<.32
    neighbours=[set() for _ in v]
    for face in f:
        for k in face:
            neighbours[k].update(face)
    colour=np.full(len(v),-1)
    for i in sorted(range(len(v)),key=lambda j:-len(neighbours[j])):
        colour[i]=min(set(range(7))-set(colour[list(neighbours[i])]))
    idx=colour[f.ravel()]
    uv=np.c_[1636+4*idx,342+2*(idx**2%7)+14*np.asarray(levels)[f.ravel()]]
    smooth=np.where(split[:,:,None],normals[:,None],n[f])
    data,ids=np.unique(np.c_[v[f.ravel()],smooth.reshape(-1,3),uv],axis=0,return_inverse=True)
    return data[:,:3],data[:,3:6],data[:,6:],ids.reshape(-1,3)


def pad(a,key,slide):
    # Sweep the same crown through both shoulders. The groove shallows
    # into a plain end radius, so no individual tooth ends in a spike.
    count=9 if slide else 7
    rows=((-4.11,.818,.42),(-3.29,1,.56),(2.95,1,.91),(3.98,.76,.91)) if slide else (
         (-4.88,.88,1),(-4.19,1,1),(4.19,1,1),(4.88,.88,1))
    points=[]
    levels=[]
    for i,(height,width,depth) in enumerate(rows):
        shoulder=i in (0,3)
        h=np.arange(-2*count,2*count+1)/4
        ridge=(.5+.5*np.cos(2*np.pi*h))**.6
        if slide:
            z=h*1.69
            x=9.92-.036*z*z+(-.48 if shoulder else -1.12+1.25*ridge)
            root=[(2.94,-7.94),(4.30,-8.06)]
            center=3
        else:
            angle=h*.136
            radius=24.13 if shoulder else 23.92+1.86*ridge
            x,z=radius*np.cos(angle),radius*np.sin(angle)
            root=[(17.05,-10.4),(19.85,-11.52)]
            center=22
        contour=root+list(zip(x,z))+[(x,-z) for x,z in root[::-1]]
        size=len(contour)
        points.extend((center+(x-center)*width*depth,height,z*width) for x,z in contour)
        polish=(5 if slide else 3)+(2 if shoulder else 0)
        levels.extend([1,3,*np.rint(polish+(2 if shoulder else 7)*ridge),3,1])
    body=[]
    tops=[]
    for i in range(3):
        for j in range(size):
            u=i*size+j
            w=i*size+(j+1)%size
            group=tops if i==1 and 2<=j<size-3 and (j-2)%4 in (1,2) else body
            group.extend([(u,u+size,w),(w,u+size,w+size)])
    # The outer contour is convex. Fan across it from the root, keeping
    # the planar ends closed and the complete shoe clear of the ways.
    for j in range(1,size-1):
        body.extend([(0,j,j+1),(3*size,3*size+j+1,3*size+j)])
    v,n,t,f=surface(points,body+tops,levels)
    base,tip=a.parts[key]['extras']['source_runs']
    base[1],tip[1]=len(body),len(tops)
    if slide:
        c,s=np.cos(np.deg2rad(16)),np.sin(np.deg2rad(16))
        frame=np.array([[1,0,0],[0,c,s],[0,-s,c]])
        old,d,uv,faces=a.unpack(key)
        y=abs((old@frame)[:,1])
        shoe=(abs(y-3.38)<.001)|(abs(y-2.61)<.001)
        foot=faces[shoe[faces].all(1)]
        assert len(foot)==28
        ids,back=np.unique(foot.ravel(),return_inverse=True)
        base[1]+=len(foot)
        v=np.vstack((old[ids],v@frame.T))
        n=np.vstack((d[ids],n@frame.T))
        t=np.vstack((uv[ids],t))
        f=np.vstack((back.reshape(-1,3),f+len(ids)))
    a.put(key,v,n,t,f)


def guides(v,n,f):
    # Ease the exposed ends only. Both hooks, the bed, and every point
    # of the sliding fit remain unchanged through the 8.4 mm stroke.
    c,s=np.cos(np.deg2rad(16)),np.sin(np.deg2rad(16))
    frame=np.array([[1,0,0],[0,c,s],[0,-s,c]])
    local=(v-[22,65,5])@frame
    lip=abs(abs(local[:,2])-13.675)<.001
    assert lip[f].all(1).sum()==lip[f].any(1).sum()==52
    x,y,z=local[lip].T
    roll=np.clip((x-1.91)/.73,0,1)
    z=z-np.sign(z)*.62*roll
    assert abs(z).min()>7.9+4.2/c
    v[lip]+=np.outer(z-local[lip,2],frame[:,2])
    d=n[lip]@frame
    cap=abs(d[:,2])>.9
    d[cap,0]+=.94*roll[cap]
    d[~cap,2]+=.13*roll[~cap]*np.sign(z[~cap])
    d[:,1]+=.24*roll*np.clip((abs(y)-3.6)/.56,-1,1)*np.sign(y)
    n[lip]=unit(d)@frame.T


def socket(a,key,repack):
    v,n,t,f=a.unpack(key)
    guides(v,n,f)
    seat=(v[:,0]>19)&(v[:,0]<24)&(abs(v[:,1]-85.3)<5.89)&(abs(v[:,2]-4)<14.46)
    cut=(seat&(abs(t[:,0]-1112)<4))[f].all(1)
    assert cut.sum()==34
    # Preserve all four original corners where the socket meets the
    # engraved plate. Roll the lip into the same depth and throat.
    points=[]
    levels=[]
    faces=[]
    for x,h,w,r,shade in ((22,5.88,14.45,0,2),(22.83,5.88,14.45,1.12,6),
                           (23.07,5.715,14.26,1.02,9),(23.07,5.29,14.08,.87,5),
                           (19.26,5.29,14.08,.87,1)):
        for j in range(4):
            for k in (range(3) if r else [1]):
                u=j*np.pi/2+np.pi/4
                angle=j*np.pi/2+k*np.pi/4
                points.append([x,85.3+np.sign(np.cos(u))*(h-r)+r*np.cos(angle),
                               4+np.sign(np.sin(u))*(w-r)+r*np.sin(angle)])
                levels.append(shade)
    foot=np.unique(v[f[cut].ravel()],axis=0)
    foot=foot[abs(foot[:,0]-22)<.001]
    assert len(foot)==4
    distance=np.linalg.norm(np.array(points[:4])[:,None]-foot,axis=-1)
    assert distance.min(1).max()<.001
    points[:4]=foot[distance.argmin(1)]
    for i in range(4):
        j=(i+1)%4
        u,w=4+3*i,4+3*j
        faces.extend([(i,u+1,u),(i,u+2,u+1),(i,j,w),(i,w,u+2)])
    for start in (4,16,28):
        for j in range(12):
            u,w=start+j,start+(j+1)%12
            faces.extend([(u,w,u+12),(w,w+12,u+12)])
    faces.extend((40,40+i,41+i) for i in range(1,11))
    p,d,uv,patch=surface(points,faces,levels)
    repack(a,key,np.vstack((v,p)),np.vstack((n,d)),np.vstack((t,uv)),f,~cut,
           ('Black oxide steel',patch+len(v)))


def apply(a,sheet,repack):
    for prefix in ('','Rear_'):
        pad(a,(prefix+'speed_brake_switch',MAT),False)
        pad(a,(prefix+'flap_thumb_switch',MAT),True)
        socket(a,(prefix+'ThrottleLever_R',MAT),repack)
