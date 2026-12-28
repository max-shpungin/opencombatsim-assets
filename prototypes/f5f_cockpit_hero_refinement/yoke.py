# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Tandem pedal yokes. Local mm. Axis centres 78 mm apart, as installed."""
import numpy as np
from generate import unit
from tread import bell, smooth, field, indexed

MAT='E3_shell_Paint_PBR'


def paint(a,sheet):
    # This strip becomes free after the two heel lands move to F2.
    for key in a.parts:
        if isinstance(key,tuple) and key[1]==MAT:
            _,_,t,f=a.unpack(key)
            uv=t[f]
            assert not ((uv.max(1)>[768,1472])&(uv.min(1)<[896,2048])).all(1).any(),key

    def patch(x,y,value,ao,rough,metal,relief):
        rgb=value[:,:,None]+[0,5,8]
        response=np.stack(np.broadcast_arrays(ao,rough,metal),axis=2)
        dv,du=np.gradient(relief)
        normal=128+127*unit(np.stack([-du,-dv,np.ones_like(du)],axis=2))
        for layer,data in ((21,normal),(22,response),(23,rgb)):
            indexed(sheet(a,layer),np.rint(np.clip(data,0,255)).astype('uint8'),x,y)

    # Short lower journals and the returned lip at the toe axle.
    # Keep the existing palette and the two previous grain strengths.
    y,x=np.indices((256,128))
    z=(x+.5-64)/1.62
    h=(216-y-.5)/1.74
    angle=np.arctan2(z,h)
    shaft=abs(z)
    lip=np.hypot(z,h)
    grain=field(shaft,14*np.sin(angle),1.8,281)
    wear=bell((shaft+5)/44)*np.maximum(0,-np.cos(angle))**2
    gleam=bell((lip-10.3)/.70)
    cuff=smooth((lip-7.6)/3)
    value=26+.8*grain+9*wear+69*cuff+38*gleam-10*bell((lip-7)/1.7)
    journal=lip<12.8

    # The cheek has a shallow relieved centre and a concentric lip.
    grain=field(x,y,2.1,694)
    stain=field(x,y,17,807)
    boss=np.hypot(z,h-78)
    dark=bell((boss-10)/4)+.83*bell((boss-26)/1.9)
    polish=bell((boss-7)/1.35)+1.6*bell((boss-29.4)/1.17)
    web=85+2*grain+4*stain-24*dark+15*polish
    patch(768,1472,np.where(journal,value,web),
          np.where(journal,255-55*bell((lip-7)/2),255-55*dark),
          np.where(journal,152-19*wear-33*cuff-24*gleam+1.5*grain,147-31*polish+4*grain),
          np.where(journal,13+98*cuff+53*gleam,22+43*polish),
          np.where(journal,.007*grain,.018*grain-.38*dark+.22*polish))

    y,x=np.indices((320,64))
    grain=field(x,y,2.1,694)
    stain=field(x,y,17,807)
    edge=abs(x+.5-32)
    touch=bell((edge-17)/5.6)*np.clip(.76+.23*stain+.13*grain,0,1)
    toe=bell((y-222)/38)
    value=84+1.5*grain+4*stain+touch*(37+14*toe)-15*smooth((edge-19)/5)
    patch(832,1728,value,255-25*smooth((edge-17)/8),
          153-52*touch+3*grain,22+107*touch,.020*grain)


def casting(crown_size=17,hub_size=9):
    vertices=[]
    faces=[]
    def row(p,uv):
        start=len(vertices)
        vertices.extend(np.c_[p,uv])
        return np.arange(start,len(vertices))
    def bridge(a,b):
        # Advance around the contour and the smaller bearing seats.
        i=j=0
        while i<len(a)-1 or j<len(b)-1:
            if j==len(b)-1 or (i<len(a)-1 and (i+1)*(len(b)-1)<=(j+1)*(len(a)-1)):
                faces.append([a[i],a[i+1],b[j]])
                i+=1
            else:
                faces.append([a[i],b[j+1],b[j]])
                j+=1

    def flat(p):
        return row(p,np.c_[832+p[:,2]*1.62,1688-p[:,1]*1.74])

    def cap(ids):
        for j in range(1,len(ids)-1):
            faces.append([ids[0],ids[j],ids[j+1]])

    for side in (-1,1):
        start=len(faces)
        # A continuous thin web inside the crank. The bottom arcs turn
        # around the installed stub. Only the journals reach the pins.
        rings=[]
        a=np.radians(np.linspace(60,300,8))
        b=np.radians(np.linspace(-160,160,crown_size))
        for k in range(4):
            r=(11.9,13.8,13.8,11.6)[k]
            low=np.c_[np.full(8,(72.8,74.4,80.35,81.94)[k]),
                      r*np.cos(a),r*np.sin(a)]
            waist=np.array([[(76,77,80.1,81.6)[k],35,-(7.1,8.9,8.9,7.1)[k]]])
            r=(30.15,32.3,32.3,30.15)[k]
            high=np.c_[np.full(crown_size,(75,76.58,80.44,81.94)[k]),
                       78+r*np.cos(b),r*np.sin(b)]
            p=np.vstack([low,waist,high,waist*[1,1,-1]])
            p[:,0]*=side
            rings.append(p)

        order=np.arange(11+crown_size)%(10+crown_size)
        length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(rings[1][order],axis=0),axis=1))]
        rows=[row(p[order],np.c_[np.full(11+crown_size,u),1744+288*length/length[-1]])
              for p,u in zip(rings,(840,848,880,888))]
        for r,s in zip(rows,rows[1:]):
            bridge(r,s)

        for k in (0,3):
            mark=len(faces)
            ids=flat(rings[k])
            foot=ids[:8]
            crown=ids[9:-1]
            # Split each wall at the two common chords. Neither axle
            # centre nor the 0.55 mm axial clearance at the toe moves.
            bridge(ids[[8,9]],ids[[-1,-2]])
            if k==0:
                bridge(ids[[7,8]],ids[[0,-1]])
                cap(foot)
                centre=flat(np.array([[side*76.65,78,0]]))[0]
                for u,w in zip(crown,np.roll(crown,-1)):
                    faces.append([u,w,centre])
                faces[mark:]=[f[::-1] for f in faces[mark:]]
            else:
                peak=flat(np.array([[side*81.94,11.6,0]]))[0]
                faces.extend(([ids[7],ids[8],peak],[peak,ids[8],ids[-1]],[peak,ids[-1],ids[0]]))
                foot=np.r_[foot,peak]
                def rim(x,y,r,theta):
                    return np.c_[np.full(len(theta),x*side),y+r*np.cos(theta),r*np.sin(theta)]
                # The compact outer bosses back the keeper and the lower
                # pin. Seat their closed ends on the original bearing axes.
                for band,y,theta,root,x,r in (
                    (crown,78,np.radians(np.arange(hub_size)*360/hub_size-160),9.3,89,7.7),
                    (foot,0,np.r_[a,2*np.pi],11.6,88,9.45)):
                    hub=flat(rim(81.94,y,root,theta)) if y else foot
                    end=flat(rim(x,y,r,theta))
                    if y:
                        bridge(np.r_[band,band[0]],np.r_[hub,hub[0]])
                    bridge(np.r_[hub,hub[0]],np.r_[end,end[0]])
                    cap(end)
        if side<0:
            faces[start:]=[f[::-1] for f in faces[start:]]

    data=np.asarray(vertices)
    f=np.asarray(faces)
    v=data[:,:3]
    points,back=np.unique(v,axis=0,return_inverse=True)
    back=back.ravel()
    triangles=points[back[f]]
    a,b,c=triangles.transpose(1,0,2)
    normal=unit(np.cross(b-a,c-a))
    # Smooth through the chamfers, even at a split texture chart.
    n=np.zeros_like(points)
    for j in range(3):
        u=unit(triangles[:,j-1]-triangles[:,j])
        w=unit(triangles[:,(j+1)%3]-triangles[:,j])
        angle=np.arccos(np.clip((u*w).sum(1),-1,1))
        np.add.at(n,back[f[:,j]],normal*angle[:,None])
    d=unit(n)[back]
    assert (d[f]*normal[:,None]).sum(2).min()>.4
    return v,d,data[:,3:],f


def apply(a,sheet,repack):
    paint(a,sheet)
    p,d,uv,patch=casting()
    for seat in ('Front','Rear'):
        for side in ('l','r'):
            key='Rudder_'+seat+'_'+side,MAT
            v,n,t,f=a.unpack(key)
            x=abs(v[:,0])
            # Replace the lower span with paired stubs. Keep the axle,
            # pins, screw keepers, outboard crank and its relief intact.
            old=((t[:,1]<256)&(((t[:,0]>1024)&(t[:,0]<1280))|
                 ((t[:,0]>1536)&(abs(x-72)<.001))|
                 ((t[:,0]>1792)&np.isin(x.round(3),[75,76,88,89]))))[f].all(1)
            assert old.sum()==438
            repack(a,key,np.vstack((v,p)),np.vstack((n,d)),np.vstack((t,uv)),
                   f,~old,('F5E | Gull gray - castings and trim',len(v)+patch))
