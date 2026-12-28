# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""The two F-2 utility lamps and the engraved regulator plate.

Retain the trunnion, lens, brightness rings, press stroke and all mounting
planes. The two pale barrels share the same turned stock. Give that stock
a continuous wrap and keep its finish separate from the other handles.
Miniature cast radii and the darkened throat of the plate are estimates.
"""
import numpy as np
from PIL import Image
from structure import Form, turn, X, Y, Z, unit, FINISH, RUBBER, STEEL, ALLOY, SHADOW
from patina import vacant


def mouths(a,sheet):
    # True rectangular cutouts are already present in the glTF. Attenuate
    # only their contact edges. No stroke, word or control may move.
    y,x=np.mgrid[:197,:337]+.5
    layer=sheet(a,5)
    pal=np.array(layer.getpalette()).reshape(-1,3)
    image=np.array(layer.crop((0,0,337,197)))
    blank=(pal[image,0]<=34)
    for lo,hi,base in ((30.85,50.96,119.03),(128.19,149.11,133.84),(284.91,306.54,119.03)):
        w,h=(hi-lo)/2,27.9
        dx=x-(lo+hi)/2
        dy=y-(base+h)
        ux=np.abs(dx)-w+1.1
        uy=np.abs(dy)-h+1.1
        sd=np.hypot(np.maximum(ux,0),np.maximum(uy,0))+np.minimum(np.maximum(ux,uy),0)-1.1
        # The drum sits 0.05 mm from the through-slot. The turn of the
        # painted lip is less than half a millimetre on the real plate.
        for boundary,ink in ((3.45,62),(2.21,164),(1.32,122)):
            image[blank&(sd<boundary)]=ink
        for index in (3,4):
            im=sheet(a,index)
            palette=np.array(im.getpalette()).reshape(-1,3)
            data=np.array(im.crop((0,0,337,197)))
            def color(rgb):
                return np.argmin(np.linalg.norm(palette-rgb,axis=1))
            if index==3:
                band=blank&(sd>-.21)&(sd<1.65)
                vertical=np.abs(dx)-w>=np.abs(dy)-h
                for s in (-1,1):
                    data[band&vertical&(s*dx>0)]=color([128-s*40,128,248])
                    data[band&~vertical&(s*dy>0)]=color([128,128+s*40,248])
            else:
                data[blank&(sd<1.84)]=color([54,145,6])
            im.paste(Image.frombytes('P',(337,197),data.tobytes()),(0,0,337,197))
    assert (pal[image[~blank],0]>34).all()
    layer.paste(Image.frombytes('P',(337,197),image.tobytes()),(0,0,337,197))


def barrel_paint(a,sheet):
    # Do not paint wear into a shared material chart. A falloff near the
    # two lips follows the actual millimetres of brushed and spun stock.
    x,y=1396,530
    vacant(a,FINISH,x,y,224,128)
    j,i=np.mgrid[:128,:224]
    t=(i+.5-16)/192*2*np.pi
    along=(j+.5-14)/100
    from_end=np.minimum(along,1-along)*53.
    rings=np.exp(-((from_end-2.23)/.28)**2)
    dirt=np.exp(-np.maximum(from_end,0)*1.15)
    land=np.exp(-((from_end-1.15)/.55)**2)
    sheen=np.cos(t)+.5*np.sin(4*t)+.25*np.cos(6*t)
    turning=.65*np.cos(2.5*j)+.44*np.cos(1.52*j)+.56*np.cos(.97*j)
    slow=np.cos(.14*j)+np.sin(.09*j-.25)
    hand=np.maximum(0.,-np.cos(t))**2*np.exp(-((along-.5)/.325)**2)
    colour=np.array([172,173,168])+np.rint(1.2*sheen+slow+turning-25*rings-15*dirt+6*land)[:,:,None]
    rough=np.round(124+turning+2*sheen+16*rings+12*dirt-23*hand+slow*3)
    orm=np.stack((255-48*dirt-24*rings,rough,68+7*land),axis=2)
    slope=np.round(np.gradient(8*rings+4*dirt,axis=0))
    norm=np.stack((0*i+128,128+slope,255-i*0),axis=2)
    for idx,v in ((28,orm),(29,colour),(30,norm)):
        im=sheet(a,idx)
        assert im.mode=='RGB'
        im.paste(Image.fromarray(np.clip(v,0,255).astype('uint8')),(x,y))


def barrel(a,repack):
    body=Form(a,'UtilityLight_Front',FINISH)
    sibling=('UtilityLight_Rear',FINISH)
    main=a.parts[body.key]
    other=a.parts[sibling]
    assert main['attributes']==other['attributes'] and main['indices']==other['indices']
    # Join 16 original edge stations at each operating piece. Interleave
    # a second set of points on the two larger straight barrel shoulders.
    x,y,z=body.p.T
    r=np.hypot(x,z)
    sel=(abs(y)>20)&(r>14)
    body.drop(sel,96)
    starts=(0,17,50,83)
    rows=[]
    for i,(count,h,d,ang,u) in enumerate(((16,-26.32,14.41,-22,544),
                                             (32,-24.1,15.32,-8.5,549),
                                             (32,21.88,15.32,7,640),
                                             (16,23.46,14.83,17,644))):
        phase=np.linspace(0,2*np.pi,count+1)
        q=np.outer(np.cos(phase),X)+np.outer(np.sin(phase),Z)
        q[-1]=q[0]
        p=q*d+h*Y
        base=body.p[(abs(r-d)<.001)&(abs(y-h)<.001)]
        # Use the precise float positions for the old mating boundaries.
        if count==16:
            near=np.linalg.norm(p[:,None]-base[None],axis=2)
            assert near.min(1).max()<.001
            p=base[near.argmin(1)]
        vec=unit(q+np.tan(np.deg2rad(ang))*Y)
        uv=np.c_[np.linspace(1412,1604,count+1),phase*0+u]
        rows.append(np.c_[p,vec,uv])
    rows=np.vstack(rows)
    fs=[]
    for i in range(16):
        a0,b,c,d=np.array(starts)+[i,2*i,2*i,i]
        fs.extend(((a0,b,b+1),(a0,b+1,a0+1),(a0+1,b+1,b+2),
                   (c,d,c+1),(d,d+1,c+1),(d+1,c+2,c+1)))
    for i in range(32):
        b,c=17+i,50+i
        fs.extend(((b,c,b+1),(c,c+1,b+1)))
    body.piece(rows[:,:3],rows[:,3:6],rows[:,6:],fs)
    body.finish(a,repack)
    other['extras']['source_runs']=[q.copy() for q in main['extras']['source_runs']]


def boots(a,repack):
    for seat in ('Front','Rear'):
        cup=Form(a,'CockpitTub_'+seat)
        x,y,z=cup.p.T
        # Retain every bearing, renew only the external ferrule on the
        # wall outside the trunnion and the two fixed strain reliefs.
        u,v=cup.uv.T
        hit=(abs(y+172)<10)&(abs(z+356)<10)&(x>418.8)&(x<435.1)&(v<=248)
        cup.drop(hit,74)
        turn(cup,[435,-172,-356],-X,[(0,9.8,4),(9.4,9.1,18)],20,SHADOW)
        turn(cup,[435,-172,-356],-X,[(9.4,9.1,28),(13.9,5.2,51)],20,STEEL)
        turn(cup,[435,-172,-356],-X,[(13.9,5.2,19),(16,4.33,52)],20,SHADOW,SHADOW)
        hit=(np.hypot(x-415,y+109)<5)&(z<-355.39)&(z>-362.67)&(u>519)&(u<761)&(v<=248)
        cup.drop(hit,22)
        turn(cup,[415,-109,-355.4],-Z,[(0,4.9,3),(6.68,3.99,16),(7.26,3.7,50)],14,RUBBER,RUBBER)
        cup.finish(a,repack)


def apply(a,sheet,repack):
    mouths(a,sheet)
    barrel_paint(a,sheet)
    barrel(a,repack)
    boots(a,repack)
