# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Aft chaff/flare plunger on each right throttle. Owner 05 shows a
pale fluted face. The cut profile and plating are estimates. Local mm.
"""
import numpy as np
from generate import unit
from consolework import coat

BUTTON='ThrottleRight_ChaffFlareBtn'
MATERIAL='F2_Finishes'


def finish(a,sheet):
    # Use a blank part of the finish sheet. Check all triangle bounds,
    # including shared streams and chart edges with no vertices inside.
    for key in a.parts:
        if isinstance(key,tuple) and key[1]==MATERIAL:
            _,_,t,f=a.unpack(key)
            p=t[f]
            assert not (((p.max(1)>[670,830])&(p.min(1)<[1006,918])).all(1)).any(),key

    y,x=np.indices((88,88))
    u,v=(x-43.5)/5.75,(y-43.5)/5.75
    r=np.hypot(u,v)
    crest=.5+.5*np.cos(u*2*np.pi/1.28)
    wear=crest*np.clip((6-r)/2,0,1)
    value=144+42*crest+10*wear-11*np.clip((r-5.2)/.9,0,1)
    coat(a,sheet,(670,830),np.rint(value)[:,:,None]+[0,3,8],
         119-37*wear,117+37*wear,221+34*crest,np.zeros_like(u))

    # Roll the pale barrel into a narrow oxidized retaining lip. Let
    # the thumb polish the edges of the nickel cap and the ferrule.
    y,x=np.indices((88,248))
    stops=[0,10,22,30,36,40,44,48,59,68,73,77,87]
    def ramp(data):
        return np.interp(y,stops,data)
    value=ramp([63,63,110,156,171,171,76,103,139,131,79,53,37])
    rough=ramp([135,135,115,90,96,96,142,130,122,106,86,111,127])
    metal=ramp([105,105,139,151,129,129,57,33,30,41,149,136,126])
    coat(a,sheet,(758,830),np.rint(value)[:,:,None]+[0,3,6],
         rough,metal,255,np.zeros_like(value))


def circle(count,x,r,roll):
    angle=np.arange(count)*2*np.pi/count
    spoke=np.c_[np.zeros(count),np.cos(angle),np.sin(angle)]
    rad=np.deg2rad(roll)
    return spoke*r+[x,0,0],spoke*np.cos(rad)+[np.sin(rad),0,0]


def bands(rows):
    # Stitch polygons by angle. Duplicate a meridian for the chart.
    positions=[]
    normals=[]
    uv=[]
    faces=[]
    start=0
    for (points,directions),height in rows:
        phi=np.mod(np.arctan2(points[:,2],points[:,1])/(2*np.pi)+.00001,1)
        order=np.argsort(phi)
        angle=np.r_[phi[order],1+phi[order[0]]]
        take=np.r_[order,order[0]]
        positions.extend(points[take])
        normals.extend(directions[take])
        uv.extend(np.c_[768+228*angle,np.full(len(take),height+762)])
        if start:
            i=j=0
            while i<len(previous)-1 or j<len(angle)-1:
                a,b=last+i,start+j
                if j==len(angle)-1 or (i<len(previous)-1 and previous[i+1]<angle[j+1]):
                    faces.append((a,a+1,b))
                    i+=1
                else:
                    faces.append((a,b+1,b))
                    j+=1
        previous,last=angle,start
        start+=len(take)
    return tuple(map(np.array,(positions,normals,uv,faces)))


def cap(a):
    # A continuous milled face. The grooves run out into a narrow
    # bevel. No independent bars or overlapping faces on the cap.
    z=np.arange(-18,19)*.32
    height=np.sqrt(6.08**2-z*z)
    y=np.stack((-height,-height+.46,height-.46,height),axis=1)
    s=np.cos(z*2*np.pi/1.28)
    x=4.89+.19*s[:,None]-np.array([.30,0,0,.30])
    front=np.stack([x,y,np.broadcast_to(z[:,None],y.shape)],axis=-1)
    normal=np.zeros_like(front)
    normal[:,:,0]=1
    normal[:,:,2]=.66*np.sin(z*2*np.pi/1.28)[:,None]
    normal[:,[0,-1],1:]+=front[:,[0,-1],1:]*.13
    normal=unit(normal)
    ids=np.arange(y.size).reshape(y.shape)
    q,w,e,r=ids[:-1,:-1],ids[:-1,1:],ids[1:,1:],ids[1:,:-1]
    face=np.stack([q,w,e,q,e,r],axis=-1).reshape(-1,3)
    front=front.reshape(-1,3)
    normal=normal.reshape(-1,3)
    chart=[714,874]+5.75*front[:,[2,1]]*[1,-1]
    edge=np.r_[ids[:,0],ids[:,-1],ids[0,1:-1],ids[-1,1:-1]]
    # Keep the 12.76 mm piston inside the exact original 13.44 mm
    # two-piece bore. Fully pressed the piston ends 0.31 mm off the bed.
    v,n,t,f=bands([(circle(16,-.25,6.38,0),78),
                   (circle(32,3.81,6.38,9),94),
                   ((front[edge],normal[edge]),104)])
    back=np.array([(0,i+1,i) for i in range(1,15)])
    f=np.vstack((f,back+len(v)))
    disc=v[:16]
    points=np.vstack((v,disc,front))
    normals=np.vstack((n,np.tile([-1.,0,0],(16,1)),normal))
    uv=np.vstack((t,[714,874]+4*disc[:,1:],chart))
    faces=np.vstack((f,face+len(v)+16))
    for prefix in ('','Rear_'):
        key=prefix+BUTTON,MATERIAL
        rows=a.parts[key]['extras']['source_runs']
        assert len(rows)==2 and rows[0][0]=='Turned nickel | Shell' and rows[1][1]==102
        rows[0][1]=len(f)
        rows[1]=['Fluted nickel face',len(face)]
        a.put(key,points,normals,uv,faces)


def ferrule(a,prefix,repack):
    key=prefix+'ThrottleLever_R',MATERIAL
    node=next(q for q in a.doc['nodes'] if q['name']==prefix+BUTTON)
    assert node['extras']['ocs_travel_mm']==-1.8
    _,s,_,c=node['rotation']
    rotation=np.array([[1-2*s*s,0,2*s*c],[0,1,0],[-2*s*c,0,1-2*s*s]])
    origin=1000*np.array(node['translation'])
    v,n,t,f=a.unpack(key)
    local=(v-origin)@rotation
    x=local[:,0]
    radius=np.linalg.norm(local[:,1:],axis=1)
    def rim(station,r):
        idx=np.where((abs(x-station)<.001)&(abs(radius-r)<.001)&(abs(t[:,0]-1112)<5))[0]
        assert len(idx)==16
        return idx
    # The first ring is partly buried in the casting. Keep every join.
    root=np.where((abs(x+14)<.001)&(abs(radius-10)<.001))[0]
    assert len(root)==14
    bore=rim(2.22,6.72)
    outer=rim(2.22,8.36)
    flange=np.isin(f,outer).any(1)
    body=((abs(x+14)<.001)&(abs(radius-10)<.001)|
          (abs(x+1.2)<.001)&(abs(radius-9.48)<.001)|
          (abs(x)<.001)&((abs(radius-8.91)<.001)|(abs(radius-6.72)<.001)))
    shoulder=(body&(t[:,0]>1500))[f].all(1)
    assert flange.sum()==64 and shoulder.sum()==86
    # The ferrule seats directly on the cast shoulder. Retire the buried
    # annular face and leave the two 16-sided guide surfaces unchanged.
    def seat(idx,angle):
        radial=unit(local[idx]*[0,1,1])
        rad=np.deg2rad(angle)
        return local[idx],radial*np.cos(rad)+[np.sin(rad),0,0]
    p,d,uv,patch=bands([(seat(root,0),116),
                        (circle(32,-1.2,9.48,13),122),
                        (circle(32,0,8.91,20),126),
                        (circle(32,.56,8.81,16),129),
                        (circle(32,1.91,8.13,46),136),
                        (circle(32,2.22,7.62,81),141),
                        (seat(bore,121),149)])
    points=p@rotation.T+origin
    for idx in (root,bore):
        dist=np.linalg.norm(points[:,None]-v[idx],axis=2)
        match=dist.min(1)<.001
        points[match]=v[idx[dist[match].argmin(1)]]
    runs=a.parts[key]['extras']['source_runs']
    assert runs[1][0]=='Black oxide steel'
    repack(a,key,np.vstack((v,points)),np.vstack((n,d@rotation.T)),
           np.vstack((t,uv)),f,~(flange|shoulder),(runs[0][0],patch+len(v)))
    # The first two strips are cast. Attribute the remaining four strips
    # to the immediately following ferrule run.
    ferrule_count=len(patch)-(len(root)+32+64)
    runs[0][1]-=ferrule_count
    runs[1][1]+=ferrule_count


def apply(a,sheet,repack):
    finish(a,sheet)
    cap(a)
    for prefix in ('','Rear_'):
        ferrule(a,prefix,repack)
