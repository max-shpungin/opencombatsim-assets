# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Developed J85 outer plates, hot liners and equipment, at source resolution."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parents[2]/'tools'/'blender'),str(HERE.parent)]
from f5e_exterior import wing_paint
from ocs_mil_std.pbr_bake import heightfield_to_opengl_normal_rgb8
from whole_aircraft.scheme import ramp,band


def exhaust():
    rng=np.random.default_rng(1549)
    color=np.zeros((520,2048,3))
    orm=np.zeros_like(color)
    height=np.zeros((520,2048))
    # Thirty-two different skins. A duller row carries the internal
    # sliding seals. Every field has a four-texel bleed to the next cut.
    for i in range(36):
        x0=512*(i%4)
        y0=57*(i//4)
        region=np.s_[y0:y0+57,x0:x0+512]
        y,x=np.mgrid[0:57,0:512]
        x=(x-13)/486
        y=(y-29)/23
        root=rng.uniform(.06,.35)
        flue=rng.uniform(.36,.84)
        grain=rng.normal(0,1,(57,512))
        draw=rng.normal(0,1,(57,1))*(.53+band(x-rng.random(),.24))
        # Change both the run and the width with each leaf. The narrow
        # contact wipes have a mechanical source on the folded margins.
        field=x+y*rng.uniform(-.063,.063)+.014*draw
        rust=band(field-root,rng.uniform(.07,.23))*rng.uniform(.17,.86)
        blue=band(field-flue,rng.uniform(.11,.49))*rng.uniform(.1,.85)
        wipe=band(abs(y)-.848,.036)*ramp(x,.02,.17)*ramp(x,.96,.84)
        dust=band(y-rng.uniform(-.38,.38),.45)*ramp(x,.18,.86)
        wear=band(x-.975,.011)+.20*band(x-.957,.014)
        start=ramp(x,.04,-.01)
        tail=ramp(x,.81,.97)
        soot=band(y,.94)*ramp(x,.55,.92)*rng.uniform(.26,.81)
        scratches=np.zeros_like(x)
        for _ in range(11):
            d=rng.uniform(-.98,.98)
            u=rng.random()
            scratches+=band(y-d-x*.017,rng.uniform(.018,.052))*band(x-u,rng.uniform(.06,.34))*rng.uniform(-8,7)
        v=(rng.uniform(78,121)+grain*1.78+draw*2.12+scratches-16*start-18*soot
             +21*wipe-18*dust+13*wear-17*tail)
        t=rust*26-blue*16
        m=201+20*wipe-35*dust-36*soot
        q=rng.uniform(96,146)+31*dust+18*rust-17*wear-32*wipe+3*draw
        h=.028*wipe+.038*wear+.005*draw
        if i>=32:
            v=v*.54+8+5*wear
            m=m*.75
            q=q*.55+83
            t=6.+.38*t
        color[region]=np.stack((v+t+4,v+.15*t,v+1.-t*.76),axis=-1)
        orm[region]=np.stack((235-43*start-20*tail-40*dust,q,m),axis=-1)
        height[region]=h
    return color[:512],orm[:512],height[:512]


def equipment(folder):
    wing_paint.bake(folder,False,lettering=True,formed_rack=True)
    color,orm,height=exhaust()
    # Lacquer on the outside of the doors follows the lower skin. Preserve
    # the pressed latch, the real joint edges and their tool witness marks.
    part=np.s_[1400:1739,4:2040,:]
    grain=np.random.default_rng(527).normal(0.,1.,(339,2036,1))
    original=np.array(Image.open(folder/'EquipmentColor.jpg'),dtype=float)[part]
    mark=ramp(188-original[:,:,:1],7.,27.)
    y,x=np.mgrid[1400:1739,4:2040]
    handling=(band(y-1559,95.)*band(x-1716,134.))[:,:,None]
    import door_stock
    surface={}
    for key,surf in [('Color',color),('ORM',orm),('Normal',heightfield_to_opengl_normal_rgb8(height,.81))]:
        normal=key=='Normal'
        path=folder/('Equipment'+key+('.png' if normal else '.jpg'))
        field=np.array(Image.open(path),dtype=np.float32)
        field[:512]=surf
        field[512:519]=field[511]
        if not normal:
            # The liner runs from x24 at the turbine to x2018 at the rim.
            strip=np.s_[524:870,:,:]
            x=np.linspace(0,1,2048)[None,:,None]
            if key=='Color':
                field[strip]*=.48+.31*ramp(x,0,.92)+.14*ramp(x,.76,1.)
            else:
                field[strip][:,:,0:1]*=.29+.57*x
                field[strip][:,:,1:2]+=18*(1-x)
            if key=='Color':
                old=field[part]-np.array([188.,196.,199.])
                field[part]=np.array([171.,182.,191.])+old*(.238+.632*mark)+1.1*grain-4.2*handling
            if key=='ORM':
                old=field[part]-np.array([247.,137.,87.])
                field[part]=np.array([248.,126.,30.])+old*(.32+.55*mark)+np.array([-1.,11.,4.])*handling
            # Keep the aluminium door and rack chips quiet.
            if key=='ORM':field[880:1380,:,2:3]*=.67
        surface[key]=field
    door_stock.prepare(surface['Color'],surface['ORM'],surface['Normal'])
    for key,field in surface.items():
        normal=key=='Normal'
        path=folder/('Equipment'+key+('.png' if normal else '.jpg'))
        out=Image.fromarray(field.clip(0,255).astype(np.uint8))
        if normal:out.save(path,optimize=True)
        else:out.save(path,quality=95,optimize=True,subsampling=0)


if __name__=='__main__':
    equipment(HERE/'_renders'/'maps')
