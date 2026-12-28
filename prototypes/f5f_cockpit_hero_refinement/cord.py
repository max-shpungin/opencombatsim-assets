# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Coiled rubber lamp feeds. Fig. 1-65, owner 32 and the F-2 mounting centres.

Retain both fixed terminations and the suspended U. Pitch, jacket and
bend radii are inferred. Lay out the longer outer strands at a closer
angular spacing than the inside of the turns. All lengths are in mm.
"""
import numpy as np
from structure import Form, RUBBER, X, Y, Z, cell, unit

TURNS=13
RADIUS=5.55
BEND=31.5
LEAD=34.5
RISE=(LEAD*2+np.pi*BEND)/(2*np.pi*TURNS)


def spiral(n):
    q=np.linspace(0,2*np.pi*TURNS,n*TURNS+1)
    s=RISE*q
    a=np.clip((s-LEAD)/BEND,0,np.pi)
    c,t=np.cos(a),np.sin(a)
    way=np.c_[np.full(len(q),415),-109+BEND*(c-1),
              -375.5-np.minimum(np.minimum(s,s[-1]-s),LEAD)-BEND*t]
    axis=np.c_[q*0,-t,-c]
    across=np.c_[q*0,c,-t]
    co,si=np.cos(q)[:,None],np.sin(q)[:,None]
    radial=-co*X-si*across
    slope=RISE*(1-(a[:,None]>0)*(a[:,None]<np.pi)*si*RADIUS/BEND)
    tangent=unit(axis*slope+RADIUS*(si*X-co*across))
    return way+RADIUS*radial,tangent,radial


def lead(back):
    # Follow a cubic from each vertical strain relief into the tangent
    # of the first turn. Carry the section frame through the reverse bend.
    y=-172 if back else -109
    a=np.array([415,y,-362.66])
    b=a-4.4*Z
    d=np.array([415-RADIUS,y,-375.5])
    c=d+7.72*unit(RADIUS*Y+RISE*Z)
    t=np.array([0,.34,.72,1] if back else [0,.26,.58,.83,1])[:,None]
    s=1-t
    p=s**3*a+3*s*s*t*b+3*s*t*t*c+t**3*d
    v=unit(s*s*(b-a)+2*t*s*(c-b)+t*t*(d-c))
    if back:
        angle=np.linspace(np.pi/2,0,4)
        elbow=np.c_[419-4*np.cos(angle),np.full(len(angle),y),-360+4*np.sin(angle)]
        dirs=np.c_[np.sin(angle),angle*0,np.cos(angle)]
        p=np.vstack(([421,y,-356],elbow,p))
        v=np.vstack((-X,-dirs,v))
    else:
        p=np.vstack(([415,y,-361],p))
        v=np.vstack((-Z,v))
    radial=[-X]
    for prev,nxt in zip(v[:0:-1],v[-2::-1]):
        r=radial[-1]
        radial.append(unit(r-(prev+nxt)*(r@nxt)/(1+prev@nxt)))
    radial=np.array(radial[::-1])
    if back:
        return p[-2::-1],-v[-2::-1],radial[-2::-1]
    return p[:-1],v[:-1],radial[:-1]


def jacket(body):
    head,tail=lead(False),lead(True)
    pos,norm,uv,faces=[],[],[],[]
    start=0
    # Twelve stations on the outer crown, seven on each shoulder,
    # five on each inner return. The last strip closes the UV seam.
    for i,n in enumerate((12,7,5,5,7,12)):
        p,t,r=[np.vstack(row) for row in zip(head,spiral(n),tail)]
        angle=np.deg2rad((0,70,144,216,290,0)[i])
        m=r*np.cos(angle)+np.cross(t,r)*np.sin(angle)
        # A pentagonal section inscribed in the nominal circle would
        # lose almost a fifth of the jacket on its flats. Balance the
        # errors on the corners and flats around the 2.06 mm radius.
        wire=2.24
        pos.append(p+wire*m)
        norm.append(m)
        s=np.r_[np.arange(-len(head[0]),0),np.arange(n*TURNS+1)/n*8,
                8*TURNS+np.arange(1,len(tail[0])+1)]
        uv.append(cell(RUBBER,np.c_[np.full_like(s,-3.75+i*1.5),s*1.69-90]))
        if i:
            # Advance whichever edge midpoint comes first. No doubled
            # vertices at changes of pitch except the single UV seam.
            a,b=0,0
            while a+1<len(prev) or b+1<len(s):
                f=base+a,start+b
                if b+1==len(s) or (a+1<len(prev) and prev[a+1]+prev[a]<=s[b+1]+s[b]):
                    a+=1
                    faces.append((*f,base+a))
                else:
                    b+=1
                    faces.append((*f,start+b))
        prev,base=s,start
        start+=len(s)
    body.piece(np.vstack(pos),np.vstack(norm),np.vstack(uv),faces)


def apply(a,sheet,repack):
    for station in ('Front','Rear'):
        body=Form(a,'CockpitTub_'+station)
        x,y,z=body.p.T
        u,v=body.uv.T
        rubber=(u>512)&(u<768)&(v<251)
        region=(x>406)&(x<424)&(y<-100)&(y>-181)&(z<-353)&(z>-451)
        boot=(z>-363)&(y>-125)&(np.hypot(x-415,y+109)>2.1)
        body.drop(region&rubber&~boot,870,896)
        jacket(body)
        body.finish(a,repack)
