# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""APQ-159 set screw recesses and enamel. Owner 20.

Retain the original flat, both hole centres and the arrow. The socket
inside each well and the wear on the rim are estimates. Local GLB mm.
"""
import numpy as np
from quadrants import Batch, F, join
from structure import unit
from land_stock import zip_sectors
from consolework import coat
from tread import smooth, bell
from patina import vacant

UV=np.array([1055,255])
KEY=np.array([472,880])


def socket(a,sheet):
    vacant(a,F,400,808,144,144)
    # Fit a dark steel socket into the shallow recess without pulling
    # the coarse pale sawtooth in the old face into the hole.
    y,x=np.mgrid[-72:72,-72:72]+.5
    r=np.hypot(x,y)/30
    side=np.maximum(abs(.8660254*x)+.5*abs(y),abs(y))/30
    broach=smooth((.62-side)/.067)
    lip=bell((r-1.96)/.111)
    land=smooth((1.22-r)/.045)
    grain=.72*np.sin(.23*x+.18*y)+.35*np.sin(.84*y-.75*x)
    shade=47+54*smooth((r-1.61)/.34)+13*lip-23*bell((r-1.32)/.08)+land*12-45*broach+grain
    coat(a,sheet,(400,808),shade[...,None]+[0,3,6],140.-27*lip-22*land+53*broach,
         148+49*land-114*broach,195.+60*smooth((r-1.43)/.48)-87*broach,
         -.40*bell((r-1.32)/.074)-.89*broach+.15*lip)
    # Surrounding plastic belongs to these four selectors only.
    y,x=np.mgrid[-14:14,-14:14]+.5
    r=np.hypot(x,y)
    inner=smooth((10-r)/3)
    shade=118-14*inner+3*bell((r-9.05)/.76)
    coat(a,sheet,(1041,241),shade[...,None]+[0,3,6],
         117.-13*inner,24.,255.,.032*inner)


def well(b,side):
    # Recover each original flat and project the die through its rim.
    v,n,t,f=b.v,b.n,b.t,b.f
    distance=np.linalg.norm(t-UV,axis=1)
    region=side*v[:,0]>0
    bore=region&(distance<9)
    pick=np.any(bore[f],1)
    corners=np.unique(f[pick])
    corners=corners[~bore[corners]]
    assert len(corners)==4
    corners=corners[np.argsort(np.arctan2(t[corners,1]-UV[1],t[corners,0]-UV[0]))]
    floor=np.unique(v[region&(distance<6)],axis=0)
    fit=np.unique(v[region&(abs(distance-8.08)<.01)],axis=0,return_index=True)[1]
    fit=np.flatnonzero(region&(abs(distance-8.08)<.01))[fit]
    assert len(fit)==8
    q=np.c_[np.ones(8),(t[fit]-UV)/4.]
    origin,u,w=np.linalg.lstsq(q,v[fit],rcond=None)[0]
    normal=-unit(np.cross(u,w))
    z=(floor-origin)@normal
    assert np.max(abs(z+.955))<.003
    a=np.deg2rad(np.arange(12)*30-135)
    d=np.deg2rad(np.arange(8)*45-135)
    rows=[]
    for angle,r,depth,tilt in ((a,2.02,0.,.18),(d,1.45,-.955,.75)):
        radial=np.c_[np.cos(angle),np.sin(angle)]
        flat=unit(radial@np.stack([u,w]))
        position=origin+flat*r+normal*depth
        norm=unit(normal-flat*tilt)
        rows.append((position,norm,KEY+r*30*radial))
    outer,inner=rows
    def walk(m,n):
        return np.array([[m+i%n if j else i%m for j,i in tri] for tri in zip_sectors(m,n)])
    face=(np.vstack((v[corners],outer[0])),np.tile(normal,(16,1)),
          np.vstack((t[corners],UV+8.08*np.c_[np.cos(a),np.sin(a)])),walk(4,12))
    rim=(*(np.vstack([i,j]) for i,j in zip(*rows)),walk(12,8))
    flat=(inner[0],np.tile(normal,(8,1)),inner[2],np.array([(0,i+1,i) for i in range(1,7)]))
    p,d,t,f=join(face,rim,flat)
    shape=p[f]
    norm=unit(np.cross(shape[:,1]-shape[:,0],shape[:,2]-shape[:,0]))
    ori=(norm[:,None]*d[f]).sum(2)
    assert (ori.min(1)*ori.max(1)>.03).all(),ori.min(1)
    f[ori[:,0]<0]=f[ori[:,0]<0,::-1]
    b.replace(pick,(p,d,t,f),0)


def apply(a,sheet,repack):
    socket(a,sheet)
    b=Batch(a,('radar_mode_knob',F))
    for sign in (-1,1):
        well(b,sign)
    b.end()
