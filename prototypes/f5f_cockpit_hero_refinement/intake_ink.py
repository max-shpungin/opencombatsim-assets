# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Stroke artwork for the two intake plates and three moving cells."""
import numpy as np
from PIL import Image, ImageDraw


def stroke(text,height,width,weight):
    def arc(x,y,a,b,start,end):
        t=np.radians(np.linspace(start,end,24))
        return list(zip(x+a*np.cos(t),y+b*np.sin(t)))

    glyph={
        'A':[[(0,1),(.5,0),(1,1)],[(.19,.64),(.81,.64)]],
        'U':[[(0,0)]+arc(.5,.68,.5,.32,180,0)+[(1,0)]],
        'X':[[(0,0),(1,1)],[(1,0),(0,1)]],
        'I':[[(.5,0),(.5,1)]],
        'N':[[(0,1),(0,0),(1,1),(1,0)]],
        'T':[[(0,0),(1,0)],[(.5,0),(.5,1)]],
        'K':[[(0,0),(0,1)],[(0,.55),(1,0)],[(.39,.34),(1,1)]],
        'E':[[(1,0),(0,0),(0,1),(1,1)],[(0,.49),(.82,.49)]],
        'D':[[(0,1),(0,0)]+arc(.42,.39,.58,.39,-90,0)+arc(.42,.61,.58,.39,0,90)+[(0,1)]],
        'O':[arc(.5,.32,.5,.32,180,360)+arc(.5,.68,.5,.32,0,180)+[(0,.32)]],
        'R':[[(0,1),(0,0)]+arc(.55,.25,.45,.25,-90,90)+[(0,.5)],[(.49,.5),(1,1)]],
        'S':[arc(.5,.23,.47,.23,-16,-230)+[(.20,.42),(.8,.58)]+arc(.5,.76,.5,.24,-51,166)],
        'C':[arc(.5,.32,.5,.32,-16,-180)+arc(.5,.68,.5,.32,180,16)],
        'L':[[(0,0),(0,1),(1,1)]],
        'P':[[(0,1),(0,0)]+arc(.54,.265,.46,.265,-90,90)+[(0,.53)]],
    }
    gap=.45
    advance=[.18 if c=='I' else 1 for c in text]
    scale=(width-weight-2)/(sum(advance)+gap*(len(text)-1))
    raster=8
    tile=Image.new('L',(width*raster,height*raster))
    draw=ImageDraw.Draw(tile)
    w=round(weight*raster)
    radius=(w-1)/2
    cursor=1+weight/2
    for letter,span in zip(text,advance):
        for path in glyph[letter]:
            pts=[(round((cursor+x*span*scale)*raster),round((1+weight/2+y*(height-weight-2))*raster)) for x,y in path]
            draw.line(pts,255,w,joint='curve')
            for x,y in pts:
                draw.ellipse((x-radius,y-radius,x+radius,y+radius),255)
        cursor+=(span+gap)*scale
    return np.array(tile.resize((width,height),Image.Resampling.BOX))/255.


def paint(a,sheet):
    # Original engraved strokes. Match the narrow unbarred I and continuous
    # bowls on the shared instrument. Rebuild relief as well as diffuse ink.
    def print_cell(cx,cy,ink,drum=False):
        h,w=ink.shape
        x=cx-w//2
        y=cy-h//2
        p=ink[:,:,None]
        rgb=[19,21,24]+p*np.array([217,214,204])
        orm=[255,148,4]-p*np.array([0,2 if drum else 5,0])
        dy,dx=np.gradient(ink)
        depth=0 if drum else .21
        normal=128+127*np.stack([-depth*dx,depth*dy,np.ones_like(dx)],axis=-1)
        for layer,field in ((14,rgb),(13,orm),(12,normal)):
            pic=sheet(a,layer)
            pal=np.array(pic.getpalette()).reshape(-1,3).astype(float)
            values,ix=np.unique(np.rint(field.reshape(-1,3)),axis=0,return_inverse=True)
            pick=np.sum((values[:,None]-pal)**2,axis=2).argmin(1)
            buf=pick[ix.ravel()].astype('uint8')
            pic.paste(Image.frombytes('P',(w,h),buf.tobytes()),(x,y))

    for x,y,w,h in [(1768,1238,174,144),(1162,1830,216,114)]:
        ink=np.zeros((h+8,w+8))
        for j,(title,width) in enumerate([('AUX',65),('INTAKE',118),('DOORS',107)]):
            y0=h//2-11+(j-1)*35
            x0=(w+8-width)//2
            ink[y0:y0+30,x0:x0+width]=stroke(title,30,width,3.05)
        print_cell(x+w//2,y+h//2,ink)
    # Preserve the 88 px detents and the original cell boundaries.
    for i,(label,w,h) in enumerate([('CLOSE',72,23),('',0,0),('OPEN',71,27)]):
        ink=np.zeros((72,94))
        if i==1:
            j,k=np.indices(ink.shape)
            ink=np.clip(7.25-abs((k+j-3)%29-14.5)+.5,0,1)
        else:
            x=(94-w)//2
            y=(72-h)//2
            ink[y:y+h,x:x+w]=stroke(label,h,w,2.52 if not i else 2.87)
        print_cell(914,449+i*88,ink,True)
