# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pilot sight fascia, red phenolic covers and instructor map-case lip."""
import numpy as np
from PIL import Image
from tread import smooth,bell,field,indexed


def camera(a,sheet):
    key='Pilot_Fittings'
    v,n,t,f=a.unpack(key)
    face=(abs(v[:,2]+558)<.01)&(v[:,1]>-105)&(v[:,1]<-45)
    plane=face[f].all(1)
    ids=np.unique(f[plane])
    assert len(ids)==14 and not np.isin(ids,f[~plane]).any()
    t[ids,0]=1270+1.50*v[ids,0]
    t[ids,1]=404-3*(v[ids,1]+75)
    a.put(key,v,n,t,f)
    # Slot edge, counter well, brushed top and the two rolled corners.
    y,x=np.indices((144,352))
    u=(x-176+.5)/1.5
    v=(y-72+.5)/3
    border=np.minimum(105-abs(u),17.8-abs(v+.2))
    slot=np.maximum(abs(u)-25,abs(v+.4)-10.6)
    w=np.maximum(abs(u-67)-25.4,abs(v-10.1)-5.56)
    edges=np.minimum(np.minimum(w,slot),border)
    grain=field(u,v,1.25,606)
    mottling=field(u,v,6.8,719)
    thumb=bell((u+7)/35)*bell((v-2)/13)
    burn=bell((edges-.52)/.61)*smooth(-.20+.55*grain+.35*mottling+.48*thumb)
    dirt=bell((edges-1.3)/1.8)
    # Match the existing LOAD / LOCK print backing exactly at its edges
    # and feather the response out into the rest of the casting.
    print_area=np.maximum(abs(u+36)-11.3,abs(v+.4)-8.4)
    cover=smooth((print_area-.55)/8.)
    cast=(1.14*grain+1.04*mottling+3*thumb-7*dirt+31*burn)
    tone=38+np.rint((cast-2)*cover)
    gloss=148+np.rint(cover*(4*grain-22*thumb-25*burn)/6)*6
    layers=[(29,[tone,tone+2,tone+5]),(28,[255-38*dirt*cover,gloss,4+cover*(26+92*burn)])]
    for layer,channels in layers:
        tile=np.clip(np.stack(channels,axis=-1),0,255).astype('uint8')
        sheet(a,layer).paste(Image.fromarray(tile),(1094,332))


def fittings(a,sheet):
    for x0 in (0,450):
        y,x=np.indices((183,445))
        d=np.minimum(np.minimum(x-31,420-x),np.minimum(y-15,172-y))
        nick=field(x,y,5.3,520+x0)
        roll=bell((d-5)/6)*smooth(.52+.41*nick)
        screw=bell((np.hypot(x-77,y-93)-11)/6)
        pic=sheet(a,2)
        data=np.array(pic.crop((x0,1541,x0+445,1724)).convert('RGB')).astype(float)
        keep=(data[:,:,0]>100)&(data[:,:,0]<160)&(data[:,:,1]<68)
        if x0:
            keep[54:135,97:300]=False
        # A satin molded surface with localized nicks along the radius.
        fleck=smooth((field(x,y,2.2,83)+nick*.5-.53)*.88)
        shift=roll*(6+31*fleck)-19*screw
        data[keep]+=np.rint(shift[keep]/3)[:,None]*3
        indexed(pic,np.clip(data,0,255).astype('uint8'),x0,1541)

    # Match the front edge of the instructor map case to the surviving
    # corner catches. The centre row is uninterrupted pressed sheet.
    pic=sheet(a,8)
    data=np.array(pic.crop((0,365,424,980)).convert('RGB')).astype(float)
    y,x=np.indices(data.shape[:2])
    contact=bell((x-10)/6)+bell((x-416)/6)
    latch=bell((x-185)/32)*bell((y-248)/65)
    screw=np.minimum(np.hypot(x-17,abs(y-561)),
                     np.hypot(x-409,abs(y-561)))
    # The printed legend shader picks up even small isolated bright
    # samples. Recess the lip and latch, keeping the top at the original gray.
    groove=bell((x-255)/9)
    tone=-38*contact-54*bell((screw-14)/6)-22*latch-16*groove
    mask=data[:,:,0]>97
    data[mask]+=np.rint(tone[mask]/4)[:,None]*4
    indexed(pic,np.clip(data,0,255).astype('uint8'),0,365)
