# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-2 test plungers and B-8 switch details in millimetres.

Retain the installed bores, stroke, hat grip section and overall height.
Use the full hard-stop circles and original tactile pitches. The roll
at the trigger mould parting line and how much polish is on the thumb
land are fitted from owner 24/25 and the cream caps in 05, 16 and 19.
"""
import numpy as np
from PIL import Image
from generate import unit
from land_stock import zip_sectors
from quadrants import Batch, join, F

B8='B8_Albedo_PBR'
PIVOTS=([-355.,-507.60,83.25],[-355.,-507.60,16.575])
PATCH=1016,968


def thumb(a):
    # Retain the exact crown, 20-fold base and all concentric steps.
    # Use a nearly uniform arc pitch as the seven narrow ridges shrink
    # towards the pip. A separate meridian normal on each edge of every
    # ridge preserves its original character under the thumb.
    body=Batch(a,('trim_roll_Front',B8))
    assert len(body.f)==780
    v,n,t,f=body.v,body.n,body.t,body.f
    axis=np.array([0.,.8,.6])
    x=np.array([0.,-.6,.8])
    y=np.cross(axis,x)
    count=[20]*6+[16]*4+[14]*2+[12]*4+[10]*2+[8]*2
    assert len(count)==20
    z=v@axis
    rows=np.unique(z.round(3))
    assert len(rows)==len(count)
    last=None
    for j in range(5,19):
        m,l=count[j:j+2]
        block=f[40*j:40*j+40]
        q=np.unique(block)
        assert len(q)==42
        bands=[]
        for r,k in ((j,m),(j+1,l)):
            ids=q[abs(z[q]-rows[r])<.002]
            assert len(ids)==21
            angle=np.linspace(0.,2*np.pi,k+1)
            ray=np.outer(np.cos(angle),x)+np.outer(np.sin(angle),y)
            ray[-1]=ray[0]
            base=ids[np.argmin(t[ids,0])]
            uv=np.c_[np.linspace(488.5,617.5,k+1),angle*0+t[base,1]]
            if r==5:
                # Exact common boundary with the unmodified lower rim.
                ii=ids[np.argsort(t[ids,0])]
                p=v[ii]
                assert np.array_equal(p[0],p[-1])
            else:
                p=z[base]*axis+(v[base]@x)*ray
            if last is not None and r==j:
                assert np.max(abs(p-last))<.0002
                p=last
            d=unit((n[base]@axis)*axis+(n[base]@x)*ray)
            bands.append(np.c_[p,d,uv])
        last=bands[1][:,:3]
        faces=np.array([[i+side*(m+1) for side,i in tri] for tri in zip_sectors(m,l)])
        body.add(0,(*np.split(np.vstack(bands),[3,6],axis=1),faces))
    ring=last[:-1]
    angle=np.arange(len(ring))*2*np.pi/len(ring)
    uv=[553.,884.]+[61.92,-30.24]*np.c_[np.cos(angle),np.sin(angle)]
    i=np.arange(1,len(ring)-1)
    body.add(0,(ring,np.tile(axis,(len(ring),1)),uv,np.c_[0*i,i,i+1]))
    body.keep[200:]=False
    body.end()


def trigger(a,sheet):
    # The step belongs to the casting. Ease the response across the
    # 0.75 mm ledge without moving either physical edge of the tongue.
    key='stick_trigger_Front',B8
    v,n,t,f=a.unpack(key)
    edge=np.isin(t[:,0].round(3),[520.75,531.5,585.25,596.])
    p,ids=np.unique(v[edge],axis=0,return_inverse=True)
    ids=ids.ravel()
    d=np.zeros_like(p)
    np.add.at(d,ids,n[edge])
    n[edge]=unit(.22*n[edge]+.78*unit(d[ids]))
    a.put(key,v,n,t,f)
    # Satin on the crown, a softer sheen on both parting edges. Both flanks use the same red.
    y,x=np.indices((72,140))+.5
    x+=483
    y+=408
    press=np.exp(-((x-558.4)/14)**2-((y-447)/20)**2)
    fillet=np.exp(-((abs(x-558.375)-26.875)/5.4)**2)
    rgb=np.array([183.,23.,20.])+press[:,:,None]*[6.,4.,2.]+fillet[:,:,None]*[4.,1.,1.]
    rough=122.-23.*press+12.*fillet
    orm=np.stack([255.-9.*fillet,rough,0*x],axis=2)
    for i,data in ((19,orm),(20,rgb)):
        sheet(a,i).paste(Image.fromarray(np.rint(data).astype('uint8')),(483,408))


def resin(a,sheet):
    from patina import vacant
    vacant(a,F,*PATCH,112,112)
    y,x=np.indices((112,112))+.5
    r=np.hypot(x-56,y-66)
    face=y>21.
    a0=np.exp(-((r-34.)/3.8)**2)
    contact=np.exp(-(r/28.)**2)
    base=np.where(face,211.+6*contact-4*a0,np.interp(y,[4,12,16],[194.,209.,215.]))
    rough=np.where(face,117.-26*contact-11*a0,np.interp(y,[4,12,16],[136.,110.,104.]))
    occlusion=np.where(face,255.,np.interp(y,[4,7,12],[212.,247.,255.]))
    rgb=base[:,:,None]+[0.,-8.,-28.]
    orm=np.stack([occlusion,rough,x*0],axis=2)
    norm=np.broadcast_to([128,128,255],rgb.shape)
    for i,data in ((29,rgb),(28,orm),(30,norm)):
        sheet(a,i).paste(Image.fromarray(np.rint(data).astype('uint8')),PATCH)


def plunger(a,sheet):
    resin(a,sheet)
    # Positive Y moves out of the socket. Three degree mould draft from guide to lip.
    # Equal angular stations keep both the side seam and collar circular.
    size=24
    angle=np.linspace(0.,2*np.pi,size+1)
    radial=np.c_[np.cos(angle),0*angle,-np.sin(angle)]
    radial[-1]=radial[0]
    def turn(axis,rows,coating):
        parts=[]
        for h,r,number,slope in rows:
            pos=axis+radial*r+[0,h,0]
            beta=np.deg2rad(slope)
            normal=radial*np.cos(beta)+[0,np.sin(beta),0]
            uv=coating+np.c_[np.linspace(0,96 if coating[0]==PATCH[0]+8 else 16,size+1),angle*0+number]
            parts.append(np.c_[pos,normal,uv])
        i=np.arange(size)
        band=np.vstack([np.c_[i,i+1,i+size+1],np.c_[i+1,i+size+2,i+size+1]])
        return (*np.split(np.vstack(parts),[3,6],axis=1),
                np.vstack([band+(size+1)*j for j in range(len(rows)-1)]))
    body=Batch(a,('anti_g_test_btn',F))
    side=turn([0.,0.,0.],[(0.,9.,4.,3),(5.40,8.72,12.,12),(6.,8.17,17.,73)],[1024,968])
    cap=side[0][-size-1:-1]
    uv=PATCH+np.array([56,66])+cap[:,[0,2]]*4.2
    i=np.arange(size)
    lid=(np.vstack([cap,[0,6,0]]),np.tile([0.,1.,0.],(size+1,1)),
         np.vstack([uv,np.mean(uv,axis=0)]),np.c_[i,(i+1)%size,0*i+size])
    assert len(body.f)==68
    body.replace(body.keep.copy(),join(side,lid),0)
    body.end()
    for prefix,center in zip(('Pilot','Instructor'),PIVOTS):
        panel=Batch(a,(prefix+'_Panels',F))
        x,y,z=(panel.v-center).T
        sel=((np.hypot(x,z)<11)&(abs(y)<3))[panel.f].all(1)
        assert sel.sum()==84
        ring=turn(center,[(-2.8,10.70,0.,10),(.2,10.21,3.,63),
                          (.2,9.59,6.,129),(-2.64,9.59,9.,180)],[292,182])
        panel.replace(sel,ring,'Graphite')
        panel.end()


def apply(a,sheet,repack):
    thumb(a)
    trigger(a,sheet)
    plunger(a,sheet)
