# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Seat upholstery, castings and the rolled edges of the upper cockpit."""
import numpy as np
from PIL import Image
from tread import field, bell, smooth, indexed
from generate import unit


def paint(pic,xy,color):
    y,x=xy
    raw=np.clip(np.rint(color),0,255).astype('uint8')
    indexed(pic,raw,x,y)


def cloth(a,sheet):
    # Fig. 1-70. Differentiate the Nomex crown, the tape with its narrow
    # selvedges and the tight hide over the headbox. The lock stitching and
    # contour follow the developed cover in ejection_seat.nomex_crown.
    body=sheet(a,11)
    pal=np.array(body.getpalette()).reshape(-1,3)
    r,g,b=pal.T
    cloth=(abs(r-g-4)<3)&(abs(g-b-22)<6)&(r>85)
    pal[cloth]+=[18,15,14]
    web=(g-r>=8)&(g-r<=15)&(r-b>=1)&(r-b<=12)
    pal[web]+=[19,19,24]
    steel=(r>100)&(g-r>2)&(b-g>0)&(b-r<12)
    pal[steel]+=np.rint((pal[steel]-154)*.32).astype(int)
    body.putpalette(np.clip(pal,0,255).astype('uint8').tobytes())

    y,x=np.indices((1024,1024))
    u=(x-511.5)*410/991
    v=110+(511.5-y)*410/991
    side=abs(u)
    dx=side-160
    dy=abs(v-110)-135
    # A parallel seam around the actual U-shaped pad with an allowance
    # over the edge roll. Puckers aim into the heel of each turn.
    border=np.hypot(np.maximum(dx,0),np.maximum(dy,0))+np.minimum(0,np.maximum(dx,dy))-21
    notch=np.hypot(np.maximum(side-70,0),np.maximum(198-v,0))+np.minimum(0,np.maximum(side-70,198-v))-24
    d=np.maximum(border,-notch)
    wave=side-88+.59*(v-183)+2*np.sin(v/15)
    tuck=bell((side-115)/42)*bell((v-175)/48)
    pull=bell((v-97)/33)*bell(u/87)
    folds=(np.cos(wave/2.45)*.58+np.sin(wave/4.4)*.64)*tuck
    for i in (-1,1):
        for j in range(5):
            slope=(j-2)*.38
            t=u*i-137
            w=v-(-20+58*j)-t*slope-2*np.sin(u*.048+j)
            folds+=bell((t-21)/33)*(bell((w-3)/3.8)-1.35*bell(w/2.2))
    seam=bell((d+3.7)/.77)
    line=bell((d+5.8)/.57)
    stitch=line*smooth((np.sin((x+y)*.73)+.62)*3.)
    fall=bell((d-1)/7.4)
    relief=-.63*seam+.32*stitch+.70*folds
    dr,dc=np.gradient(relief*2.42)
    normal=sheet(a,9)
    patch=np.asarray(normal.crop((0,0,1024,1024)).convert('RGB')).astype(float)
    delta=np.stack((-dc,dr,np.zeros_like(dc)),axis=-1)
    patch=128+127*unit(patch-128+4*np.rint(delta*21))
    paint(normal,(0,0),patch)
    # Preserve the woven draft. Dye is rubbed out on the front roll and
    # compressed beneath the latch and the shoulder belt ends.
    wear=bell((v-214)/49)*bell((side-130)/37)
    buckle=bell((u+3)/37)*bell((v-86)/30)
    lap=bell((v-92+.18*side)/21)*bell((side-87)/67)
    dye=np.rint((9*folds-23*seam+32*stitch-14*fall-13*pull+10*wear-76*buckle-31*lap)/4)*4
    rgb=np.asarray(body.crop((0,0,1024,1024)).convert('RGB')).astype(float)
    paint(body,(0,0),rgb+dye[:,:,None])

    # Black vinyl at the headrest, lumbar roll and side guards. Replace
    # the regular stamped dot repeat with stretched leather grain. Pressure
    # fans at both lower corners die away towards the head contact area.
    y,x=np.indices((512,640))
    u=(x-320)*330/607
    v=(256-y)*330/479-25
    flank=abs(u)-(.25*(-v)+88)
    tension=bell((flank+14)/20)*bell((v+71)/99)
    ridges=0.
    for j in range(6):
        across=v+126-34*j+(.5-j*.28)*flank+.024*flank**2+2*np.sin(.07*u)
        ridges+=bell((across-2)/3.2)-bell(across/2.6)
    burn=bell(u/62)*bell((v+35)/81)
    value=30+4*tension*ridges
    paint(body,(1024,0),np.stack([value,value+3,value+8],axis=-1))
    dr,dc=np.gradient(.62*tension*ridges)
    paint(normal,(1024,0),128+127*unit(np.stack([-.7*dc,.7*dr,np.ones_like(dc)],axis=-1)))
    orm=sheet(a,10)
    sheen=141-28*burn+11*tension
    paint(orm,(1024,0),np.stack([0*burn+255,sheen,burn*0+4],axis=-1))

    # Lockstitched selvedges and densely plied webbing. A narrow raised
    # binding casts a trough between the edge tape and the load-bearing warp.
    y,x=np.indices((1024,384))
    u=np.minimum(x,383-x)
    warp=np.cos(x*np.pi/4)
    braid=np.cos((x+y)*np.pi/6.)+.38*np.cos((x-y)*np.pi/3.)
    seam=bell((u-46)/2.6)
    thread=bell((u-46)/1.6)*smooth((np.sin(.44*y)+.53)*5)
    shade=9*warp+3*braid-37*seam+68*thread-16*bell((u-37)/2.5)+14*bell((u-33)/2.8)
    old=np.asarray(body.crop((640,1024,1024,2048)).convert('RGB')).astype(float)
    woven=np.stack([126+shade,139+shade,124+shade],axis=-1)
    woven+=np.where((y>875)&(old[:,:,0]>165),50.,0.)[:,:,None]
    blend=smooth((u-26)/5)
    paint(body,(1024,640),old+(woven-old)*blend[:,:,None])
