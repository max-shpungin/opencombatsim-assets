# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Starboard F-2 lighting and map-case fasteners, T.O. 1F-5E-1 Figs 1-25/26.

The generic MS25212 population rule adds a centre pair on every long plate.
Use the four end catches on these installations. The smaller fastener centres
are visual fits on the installed plate, millimetres along the inclined rail.
"""
import numpy as np
from PIL import Image
from generate import unit

ANGLE=np.deg2rad(8.5)
BASIS=np.array([[1.,0,0],[0,-np.sin(ANGLE),-np.cos(ANGLE)],
                [0,np.cos(ANGLE),-np.sin(ANGLE)]])
ORIGIN=np.array([355.,-515.,0.])
RAIL=136.525/2
PITCH=9.525


def clean_seats(a,sheet,layer,x,y,density,case):
    # fasteners.grommet stamped the same recess into the panel's normal,
    # occlusion, and colour charts. Replace just those unlettered margins
    # from intact paint at the same distance from the rolled edge. Map
    # cases retain their original centre island despite the longer lids.
    for side in (-1,1):
        u,v=x+side*RAIL*density,y+PITCH*.5*density
        x0,x1=sorted(round(x+side*density*r) for r in (56.8,72.7))
        y0,y1=round(v-11.6*density),round(v+11.6*density)
        yy,xx=np.mgrid[y0:y1,x0:x1]
        mask=np.hypot(xx+.5-u,yy+.5-v)<11.55*density
        for i in (layer-2,layer-1,layer):
            pic=sheet(a,i)
            block=np.array(pic.crop((x0,y0,x1,y1)))
            height=y1-y0
            rows=np.array(pic.crop((x0,y0-height,x1,y0)))
            if i==layer:
                red=np.asarray(pic.getpalette())[::3]
                for tile in (block,rows):
                    samples=red[tile[mask]]
                    assert (samples<115).all()
                    if case:
                        assert (samples>75).all()
            block[mask]=rows[mask]
            pic.paste(Image.frombytes('P',(x1-x0,y1-y0),block.tobytes()),(x0,y0))


def screw(x,y,r,clock):
    # Same cross-drive chart and 1.30 mm crown as the existing hinge
    # screws. Bury the skirt slightly into the 4.6 mm lightplate face.
    theta=np.arange(12)*np.pi/6
    ring=np.c_[np.cos(theta+clock),np.sin(theta+clock),np.zeros(12)]
    points=np.vstack([r*ring+[x,y,4.54],[x,y,5.9]])
    slope=2*r*1.36/(r*r-1.36**2)
    normals=np.vstack([unit(slope*ring+[0,0,1]),[0,0,1]])
    uv=[1748.5,92.5]+66.5*np.vstack([np.c_[np.cos(theta),-np.sin(theta)],[0,0]])
    index=np.arange(12)
    return np.c_[ORIGIN+points@BASIS,normals@BASIS,uv],np.c_[index,(index+1)%12,index*0+12]


def apply(a,sheet,repack):
    for station,lighting,case,units in (('Pilot_Panels',228.075,-10.05,32),
                                       ('Instructor_Panels',437.625,113.775,40)):
        rear=station=='Instructor_Panels'
        hardware=station,'F2_hardware_Paint_PBR'
        finishes=station,'F2_Finishes'
        h,d,u,g=a.unpack(hardware)
        v,n,t,f=a.unpack(finishes)
        # Identify complete AJ5 heads and their dedicated sillwork returns
        # from the two centre notches in the original inclined frame.
        x,y,z=(BASIS@(h-ORIGIN).T)
        centre=np.linalg.norm(u-[1544.5,104.5],axis=1)<.001
        notch=centre&(abs(abs(x)-RAIL)<.001)&(abs(z-5.85)<.001)
        band=(t[:,0]>8)&(t[:,0]<128)&(t[:,1]>932)&(t[:,1]<1116)
        drop=np.zeros(len(g),bool)
        remove=np.zeros(len(f),bool)
        for origin in (lighting,case):
            ids=np.flatnonzero(notch&(abs(y-origin+PITCH*.5)<.001))
            assert len(ids)==2 and x[ids].prod()<0
            for i in ids:
                head=(g==i).any(1)
                press=(band&(np.linalg.norm(v-h[i],axis=1)<10))[f].all(1)
                assert head.sum()==(16 if x[i]<0 else 10) and press.sum()==21
                drop|=head
                remove|=press
        assert not np.isin(f[remove],f[~remove]).any()
        assert not np.isin(g[drop],g[~drop]).any()
        repack(a,finishes,v,n,t,f,~remove)
        # Retain the existing two end screws on the hinge leaf. Fig 1-26
        # shows five heads along that leaf and five inside the lightplate.
        # Fig 1-25 has no corresponding five-head pattern on the pilot bank.
        end=units*PITCH/2-9.7
        small=[screw(49.5,case+w,2.83,.21+j*.76)
               for j,w in enumerate(np.linspace(-end,end,5 if rear else 4)[1:-1])]
        if rear:
            for j,(x0,y0) in enumerate(((0,64),(-56,24),(56,24),(-30,-26),(0,-65))):
                small.append(screw(x0,lighting+y0,3.46,.37+j*.82))
        extra=np.vstack([row for row,_ in small])
        patch=np.vstack([faces+len(h)+13*j for j,(_,faces) in enumerate(small)])
        repack(a,hardware,np.vstack([h,extra[:,:3]]),np.vstack([d,extra[:,3:6]]),
               np.vstack([u,extra[:,6:]]),g,~drop,('F-2 hardware',patch))


# Restore the raw stamps before applying wear on top of the enamel.
def clean(a,sheet):
    for chart in ((5,172.5,1524.5,2.325,True),(8,212.5,612,2.875,True)):
        clean_seats(a,sheet,*chart)


def lightplates(a,sheet):
    # Keep the old stamps through installed.console, then clear both
    # the impression and the contact shading of the removed hardware.
    for x,y in ((172.5,1097.5),(541.5,1822.5)):
        clean_seats(a,sheet,5,x,y,2.325,False)
