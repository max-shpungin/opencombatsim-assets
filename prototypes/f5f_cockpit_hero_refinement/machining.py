# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Stationary metalwork for the two AUX indicators. Dimensions in mm."""
import numpy as np
from generate import unit


def cards(v,n,t,f,keep):
    # Circular cases mask the printed discs. Bound each original circle
    # with its tangent octagon inside the metal shell. Same affine artwork.
    _,index=np.unique(np.round(v,3),axis=0,return_inverse=True)
    merged=index.ravel()[f]
    ids=np.arange(len(v))
    while True:
        prev=ids.copy()
        np.minimum.at(ids,merged.ravel(),np.repeat(ids[merged].min(1),3))
        ids=ids[ids]
        if np.array_equal(prev,ids):
            break
    group=ids[merged[:,0]]
    discs=0
    for label,num in zip(*np.unique(group,return_counts=True)):
        if num!=30:
            continue
        q=np.where(group==label)[0]
        ix=np.unique(f[q])
        if np.ptp(v[ix,2])>.001 or np.ptp(v[ix,0])<40:
            continue
        xy=v[ix,:2]
        ctr=(xy.min(0)+xy.max(0))*.5
        rad=np.linalg.norm(xy-ctr,axis=1)
        assert len(np.unique(xy.round(3),axis=0))==32 and np.ptp(rad)<.001 and np.min(n[ix,2])>.999
        fit=np.c_[xy,np.ones(len(ix))]
        coeff=np.linalg.lstsq(fit,t[ix],rcond=None)[0]
        assert np.max(abs(fit@coeff-t[ix]))<.002
        angle=np.arange(8)*np.pi/4+np.pi/8
        octagon=ctr+np.c_[np.cos(angle),np.sin(angle)]*rad.mean()/np.cos(np.pi/8)
        assert np.max(abs(octagon-ctr))<=rad.max()+.001
        v[ix[:8],:2]=octagon
        t[ix[:8]]=np.c_[octagon,np.ones(8)]@coeff
        f[q[:6]]=ix[[[0,j,j+1] for j in range(1,7)]]
        keep[q[6:]]=False
        discs+=1
    assert discs in (15,16),discs


def rounded(points,radii,steps):
    # True tangent fillets. All loops are CCW as seen from the seat.
    points=np.asarray(points,float)
    edge=unit(np.roll(points,-1,axis=0)-points)
    normals=edge[:,::-1]*[1,-1]
    xy=[]
    outward=[]
    for i,(p,r,k) in enumerate(zip(points,radii,steps,strict=True)):
        u,w=normals[i-1],normals[i]
        center=p-(u+w)*r/(1+u@w)
        alpha=np.arctan2(*u[::-1])
        theta=np.linspace(alpha,alpha+np.arccos(u@w),k+1)
        q=np.c_[np.cos(theta),np.sin(theta)]
        assert np.linalg.norm(q[-1]-w)<1.e-6
        xy.extend(center+q*r)
        outward.extend(q)
    return np.array(xy),np.array(outward)


def land(outside,hole):
    # Stitch two convex polygons in a plane. Each hole edge connects
    # to the outer support vertex in its normal direction.
    m=len(outside)
    e=np.roll(hole,-1,axis=0)-hole
    cut=np.argmax((e[:,::-1]*[1,-1])@outside.T,axis=1)
    result=[]
    for i,stop in enumerate(cut):
        last=cut[i-1]
        for k in range(last,last+(stop-last)%m):
            result.append((k%m,(k+1)%m,m+i))
        result.append((stop,m+(i+1)%len(hole),m+i))
    tri=np.array(result)
    ab,ac=np.diff(np.vstack([outside,hole])[tri],axis=1).transpose(1,0,2)
    assert len(tri)==m+len(hole) and np.min(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0])>.0001
    return tri


def indicator(a,rear,trim,repack):
    seat='Instructor' if rear else 'Pilot'
    trim(a,seat)
    key=seat+'_Fittings'
    v,n,t,f=a.unpack(key)
    center=np.array([244,-184] if rear else [356,-248])
    r=np.linalg.norm(v[:,:2]-center,axis=1)
    disk=(abs(r-(9 if rear else 10))<.01)&(abs(v[:,2]+694)<1)&(abs(t[:,0]-1644)<4)
    x,y,z=v.T
    onplate=((x>=214.9)&(x<311)&(y>-203)&(y<-150) if rear else
             (x>336)&(x<376)&(y>-276)&(y<-194))
    plate=onplate&(abs(t[:,0]-759)<2)&(abs(z+697)<3.1)
    remove=disk[f].all(1)|plate[f].all(1)
    assert remove.sum()==58+(20 if rear else 38)
    added=[]
    def surface(xy,depth,normals,uv,tri):
        nonlocal v,n,t
        added.extend(len(v)+np.array(tri))
        v=np.vstack((v,np.c_[xy,np.broadcast_to(depth,len(xy))-700]))
        n=np.vstack((n,normals))
        t=np.vstack((t,uv))

    def band(x,z,w,h,normal,start,end,low,high,origin=0):
        # Separate tangent frames for the barrel, cut edge, lip and bore.
        length=len(x)
        tri=[]
        for j in range(length):
            i=j+length+1
            tri.extend([(j,j+1,i),(j+1,i+1,i)])
        steps=np.r_[0,np.cumsum(np.linalg.norm(x-np.roll(x,-1,axis=0),axis=1))]
        u=210+steps*176/steps[-1]
        for xy,d,tilt,row in [(x,z,start,low),(w,h,end,high)]:
            b=np.radians(tilt)
            norm=np.c_[normal*np.cos(b),np.full(length,np.sin(b))]
            surface(origin+np.vstack([xy,xy[0]]),d,np.vstack([norm,norm[0]]),
                    np.c_[u,np.full(len(u),row)],tri if d==z else [])

    if rear:
        plate,edge=rounded([(215,-202),(310,-202),(310,-188),(215,-149.8)],
                           [4,4,2.8,3.8],[5,5,4,11])
    else:
        plate,edge=rounded([(337,-275),(390,-275),(390,-261),(362,-195),(337,-195)],
                           [7,7,6,3.4,2.6],[6,6,2,4,9])
    face=plate-edge*.49
    band(plate,.02,plate,5.01,edge,0,0,705,719)
    band(plate,5.01,face,5.5,edge,7,85,720,735)
    a0=np.arange(44)*np.pi/22
    radial=np.c_[np.cos(a0),np.sin(a0)]
    band(radial*10.52,5.43,radial*10.52,8.9,radial,0,0,742,759,center)
    band(radial*10.52,8.9,radial*10.16,9.26,radial,5,83,761,773,center)
    # Narrow raised lip, a flat face with a separate machined aperture.
    outer=radial*9.50
    band(radial*10.16,9.26,outer,9.11,radial,90,116,775,793,center)
    hole,inset=rounded([(-7.9,-5.55),(7.9,-5.55),(7.9,5.55),(-7.9,5.55)],
                       [2.37]*4,[7]*4)
    ring=np.vstack((outer,hole))
    surface(center+ring,9.11,np.tile([0,0,1],(len(ring),1)),[560,727]+ring*[8,-8],land(outer,hole))
    # Tapered aperture. The bevel runs down to the drum in one cut.
    mouth=hole-.39*inset
    band(hole,9.11,mouth,7.36,inset,138,180,798,829,center)
    repack(a,key,v,n,t,f,~remove,('Parkerized steel',added))

    dial=('Rear_'*rear+'Dial_AuxDoors','E3_Legends_PBR')
    v,n,t,f=a.unpack(dial)
    v[:,0]*=7.97/6.9
    v[:,1]*=5.93/5.25
    n[:,1]=v[:,1]*.020
    t[:,0]=914+np.sign(t[:,0]-914)*46.25
    a.put(dial,v,unit(n),t,f)

    key=(seat+'_Panels','E3_Legends_PBR')
    v,n,t,f=a.unpack(key)
    keep=np.ones(len(f),bool)
    cards(v,n,t,f,keep)
    added=[]
    for x,y in ([(224,-164),(301,-194)] if rear else [(345,-202),(367,-268)]):
        k=(np.linalg.norm(v[:,:2]-[x,y],axis=1)<2.6)&(t[:,1]>1391)&(t[:,1]<1489)
        assert k.sum()==9
        keep[k[f].all(1)]=False
        axis=v[k,:2][t[k,0].argmax()]-[x,y]
        phase=np.arctan2(*axis[::-1])
        theta=np.arange(20)*np.pi/10
        rad=np.c_[np.cos(theta+phase),np.sin(theta+phase)]
        xy=[377,-254] if x==367 else [x,y]
        surface(np.vstack([xy,xy+rad*(3 if rear else 3.35)]),[6.63]+[5.48]*20,
                np.vstack([[0,0,1],unit(np.c_[rad,np.full(20,1.23)])]),
                [1984,1440]+np.vstack([[0,0],48*np.c_[np.cos(theta),-np.sin(theta)]]),
                [(0,1+j,1+(j+1)%20) for j in range(20)])

    lx,ly=(275,-190) if rear else (356,-222)
    mask=(abs(v[:,0]-lx)<18.1)&(abs(v[:,1]-ly)<12.1)&(abs(v[:,2]+694.4)<.01)
    assert mask.sum()==4
    v[mask,2]=-694.5
    scale,offset=(.94,[274,-190.6]) if rear else ([.87,.96],[354,-222.5])
    v[mask,:2]=(v[mask,:2]-[lx,ly])*scale+offset
    delta=v[mask,:2]-offset
    inside=v[mask,:2][np.argsort(np.arctan2(delta[:,1],delta[:,0]))]
    patches=np.vstack((face,inside))[land(face,inside)]
    count=len(patches)
    surface(patches.reshape(-1,2),5.5,np.tile([0,0,1],(count*3,1)),
            np.tile([[876,420],[880,420],[876,424]],(count,1)),np.arange(count*3).reshape(-1,3))
    repack(a,key,v,n,t,f,keep,('F5E engraved instrument artwork',added))
