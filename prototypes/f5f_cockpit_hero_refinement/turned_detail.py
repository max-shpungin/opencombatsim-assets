# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Turned LOAD/LOCK slider and breaker hardware, glTF mm. Preserve the
f2_camera and f2_trim axes, stroke, knurl courses, and mating diameters."""
import numpy as np
from structure import SHELL,unit
from quadrants import Batch,join,F
from relief_cost import bridge
from sill_fit import bodies,surface,strip
from tread import field,bell


def course(u,w,ink,loc=(0,0,0)):
    # Each ring carries radius, depth, count and unit-normal angle from radial.
    # The seam on a cylindrical development is explicit, never interpolated.
    def row(spec):
        r,z,k,tilt=spec
        a=2*np.pi*np.arange(k)/k
        e=np.c_[np.cos(a),np.sin(a)]
        t=np.deg2rad(tilt)
        return np.c_[r*e,z+0*a]+loc,np.c_[np.cos(t)*e,np.sin(t)+0*a],e
    p,n,e=row(u)
    q,m,d=row(w)
    if isinstance(ink,tuple):
        x,y,scale=ink
        tc=[x,y]+scale*np.vstack((u[0]*e,w[0]*d))
        faces=bridge(np.arange(len(p)),len(p)+np.arange(len(q)))
        return surface(np.vstack((p,q)),np.vstack((n,m)),tc,faces)
    from hoodtrim import bridge as zipband
    def band(r):
        return r[np.arange(len(r)+1)%len(r)]
    def uv(r,z):
        return np.c_[np.linspace(ink-48,ink+48,len(r)+1),np.full(len(r)+1,z)]
    return surface(np.vstack((band(p),band(q))),np.vstack((band(n),band(m))),
                   np.vstack((uv(p,48),uv(q,208))),zipband(len(p),len(q)))


def spin(rows,ink,loc=(0,0,0)):
    return join(*(course(r,s,ink,loc) for r,s in zip(rows,rows[1:])))


def metal(a,sheet):
    # F-2 unused inset. No borrowed labels or adjacent button texels.
    for k in a.parts:
        if k[1]!=F:continue
        v,n,t,f=a.unpack(k)
        assert not (((t[f].min(1)<[1502,256])&(t[f].max(1)>[1380,160])).all(1)).any(),k
    from PIL import Image
    y,x=np.indices((96,122),dtype=float)
    x+=1380.5
    y+=160.5
    r=np.hypot(x-1422,y-207)/8.25
    grain=field(x,y,1.27,48)
    spin=field(r*18,0*x,1.41,51)
    rim=bell((r-3.95)/.32)+bell((r-1.53)/.15)
    groove=bell((r-1.19)/.18)
    side=x>1465
    dark=np.clip((1.53-r)*3.8,0,1)
    tone=156+17*rim-106*dark-17*groove+2.6*grain+3.7*spin
    tone[side]=139+grain[side]*2.1+np.sin(.8*x[side])*3
    rough=111-31*rim+34*dark+6*spin
    h=.026*rim-.038*groove+.002*grain
    h[side]=0
    dy,dx=np.gradient(h)
    maps=(np.stack((255-dark*60,rough,184-dark*73),axis=2),
          tone[...,None]+[-4,0,3],
          128+127*unit(np.stack((-8*dx,8*dy,np.ones_like(dx)),axis=2)))
    for idx,src in zip((28,29,30),maps):
        sheet(a,idx).paste(Image.fromarray(src.round().clip(0,255).astype('uint8')),(1380,160))


def slider(a):
    b=Batch(a,('sight_camera_load_lock',F))
    assert [r[1] for r in b.runs]==[90,8,2]
    def band(r,z,h,t,tilt,angle):
        a=np.arange(h+1)*2*np.pi/h
        d=np.c_[np.cos(a),np.sin(a)]
        d[-1]=d[0]
        s=np.deg2rad(tilt)
        return np.c_[r*d,z+0*a],np.c_[np.cos(s)*d,np.sin(s)+0*a],np.c_[t+0*a,167+angle*a]
    def barrel(r,z,q,w,k,x1,x2,head,foot):
        p,n,t=band(r,z,k,x1,head,12)
        u,m,h=band(q,w,k,x2,foot,12)
        return strip(p,u,n,m,t,h)
    chart=(1422,207,8.25)
    b.keep[:]=False
    b.add(0,join(barrel(2.8,-6,2.8,2.18,20,1472,1483,0,0),
                 spin([(2.8,2.18,20,-79),(4.62,2.53,36,-49)],chart),
                 barrel(4.62,2.53,4.62,5.69,36,1484,1497,-22,5),
                 spin([(4.62,5.69,36,5),(4.46,6.08,36,40),(4.05,6.4,36,85),
                       (1.57,6.4,24,90),(1.24,6.23,24,144)],chart)))
    b.add(1,barrel(1.24,6.23,1.18,4.1,24,1471,1481,174,180))
    b.add(2,spin([(1.18,4.1,24,90),(0,4.1,1,90)],chart))
    b.end()


def wire():
    # Smooth section across the throat. Exact axial, width and crown datums.
    a=np.linspace(0,2*np.pi,33)
    q=np.linspace(0,2*np.pi,9)
    s,c=np.sin(a),np.cos(a)
    s[0]=s[-1]=c[8]=c[24]=s[16]=0
    row=[]
    for j,t in enumerate(q):
        x=1.36*np.sin(t)
        r=8.395-1.285*np.cos(t)
        if j==8:x=0
        v=np.c_[x+0*s,r*s,15.5-r*c]
        n=unit(np.c_[x/1.36**2+0*s,-s*np.cos(t)/1.285,c*np.cos(t)/1.285])
        row.append((v,n,np.c_[880+4*j+0*s,232-208*a/(2*np.pi)]))
    return join(*(strip(p,u,n,m,t,h) for (p,n,t),(u,m,h) in zip(row,row[1:])))


def knurl():
    # Three repeats of the original longitudinal ribs. Same phase as the source.
    bands=[]
    for j in range(3):
        a=np.linspace(0,1,11)
        t=(j+a)*2*np.pi/3-np.pi/6
        d=np.c_[np.cos(t),np.sin(t),t*0]
        uv=np.c_[193.5+224*a,a*0+489.5]
        bands.append(strip(6.29*d-[0,0,.3],6.29*d+[0,0,6.26],d,d,uv,uv-[0,136]))
    return join(*bands)


def breaker(a,seat,rear):
    org=np.array([383,-168+170*rear,-1220+92*rear])
    b=Batch(a,(seat+'Canopy_Frame',SHELL))
    ids,count,lo,hi=bodies(b.v-org,b.f)
    def ring(r,z0,z1):
        mask=(abs(lo-[-r,-r,z0])<.002).all(1)&(abs(hi-[r,r,z1])<.002).all(1)
        assert mask.sum()==1
        return mask[ids]
    # Leave the complete diamond wrap on the handle. Its 16 point end
    # is common with the first row of the new rounded rear bumper.
    b.replace(ring(12.18,113.8,130),join(
        spin([(11.12,125.4,16,-22),(12.18,127.7,32,-9),(12.03,129,32,30),
              (11.33,130,32,74)],1408,org),
        spin([(11.33,130,32,74),(4.5,130,20,90)],(1664,128,8),org),
        spin([(4.5,130,20,180),(4.5,113.8,20,180)],1664,org),
        spin([(4.5,113.8,20,90),(0,113.8,1,90)],(384,128,12),org)),0)
    # Through-bored collar on the retained stop tab. A rolled rim at
    # either end catches the highlight without softening the flat lands.
    b.replace(ring(8.45,134,140),join(
        spin([(4.39,134,20,-90),(7.76,134,32,-83),(8.45,134.72,32,-19)],(1152,128,11),org),
        spin([(8.45,134.72,32,-19),(8.45,139.28,32,19)],1152,org),
        spin([(8.45,139.28,32,19),(7.76,140,32,83),(4.89,140,20,90),
              (4.39,139.58,20,162)],(1152,128,11),org),
        spin([(4.39,139.58,20,180),(4.39,134,20,180)],1664,org)),0)
    b.end()
    name='BreakerPin_'+('Rear' if rear else 'Front')
    b=Batch(a,(name,SHELL))
    b.replace(b.keep.copy(),join(
        spin([(3.78,-27.6,20,0),(3.78,-.3,20,0)],896),
        spin([(3.78,-.3,20,-90),(6.29,-.3,30,-74)],(896,128,13)),
        spin([(6.29,6.26,30,17),(5.17,7.22,30,80),(0,7.22,1,90)],(896,128,13)),wire()),0)
    b.end()
    b=Batch(a,(name,F))
    b.replace(b.keep.copy(),knurl(),0)
    b.end()


def apply(a,sheet,repack):
    from finish import refresh
    from wheel_backs import separate
    for name in ('BreakerPin_Front','BreakerPin_Rear'):
        for mat in (SHELL,F):
            key=(name,mat)
            separate(a,[key],[k for k in a.parts if isinstance(k,tuple) and k!=key])
    metal(a,sheet)
    slider(a)
    refresh(a)
    for rear,seat in enumerate(('Pilot','Instructor')):
        breaker(a,seat,rear)
        refresh(a)
