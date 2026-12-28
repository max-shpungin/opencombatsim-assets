# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors


"""Fig. 1-28, instructor compass correction card sleeves.

Use the two original 47 x 67 mm stampings, 8 mm relief, .23 mm edge
roll and .76 mm stock from avionics.correction_cards. The old reduced
mesh fell through the backer along two diagonals. Preserve the bent
side and bottom clips and the original .02 mm bite into the backer.
Only the two phenolic faces and their thumb radii change.
"""

import numpy as np
from PIL import Image
from quadrants import Batch, F
from structure import unit


angle=np.radians(14.)
FRAME=np.array([[1.,0.,0.],[0.,np.cos(angle),-np.sin(angle)],
                [0.,np.sin(angle),np.cos(angle)]])
ORIGIN=np.array([0.,-674.6997,-611.8771])
B=23.27
R=8.23
CENTRE=8.232
BOTTOM=-58.538
SCALE=1.64


def recess():
    # Nested profiles run left to right. The inset reaches the backing
    # underneath the lip. The broad face remains a true plane throughout.
    # Its entire front, including the two tangencies, needs the same
    # normal. Otherwise the bevel interpolates across the whole pocket.
    arc=np.linspace(np.pi,0.,17)
    direction=np.c_[-np.cos(arc),np.sin(arc)]
    mouth=np.c_[np.r_[-B,-R*direction[:,0],B],
                np.r_[CENTRE-.23,CENTRE-R*direction[:,1],CENTRE-.23]]
    mouth[[1,-2],1]-=.23
    shape=np.vstack(([0.,1.],direction,[0.,1.]))
    # Shared corner at the intersection of the eased radius and straight lips.
    shape[[1,-2],1]=1.
    rings=[]
    for inset,depth,rise,travel in ((0.,0.,0.,0.),(.23,-.23,.90,.94),(.23,-.76,1.,2.0)):
        v=np.c_[mouth+inset*shape,np.full(len(mouth),depth)]
        n=np.c_[unit(shape)*rise,np.full(len(v),np.sqrt(1.-rise*rise))]
        rings.append((v,n,mouth+travel*shape))
    foot=np.array([[-B,BOTTOM,0.],[B,BOTTOM,0.]])
    rings.append((foot,np.array([[0.,0.,1.],[0.,0.,1.]]),foot[:,:2]))
    v,n,chart=(np.vstack(z) for z in zip(*rings))
    count=len(mouth)
    k=np.arange(count-1)
    foot=len(v)-2
    fan=np.c_[foot+(k>=count//2),k+1,k]
    start=np.r_[k,k+count]
    faces=np.vstack((fan,[foot,foot+1,count//2],np.c_[start,start+1,start+count],
                     np.c_[start+count,start+1,start+count+1]))
    # Both bent edges are joined to the whole unbroken opening.
    edges=np.vstack([faces[:,[j-1,j]] for j in range(3)])
    assert len(set(map(tuple,edges)))==len(edges)
    assert np.all(v[faces[:count],2]==0.)
    delta=v[faces[:,1:]]-v[faces[:,:1]]
    normals=unit(np.cross(delta[:,0],delta[:,1]))
    assert (normals[:,None]*n[faces]).sum(2).min()>.12
    return v,n,chart,faces


def contact(a,sheet,centre,side):
    # Both sleeve faces have their own sampling field. Faint local rub
    # under the thumb and finger, more polished on the top return.
    y,x=np.mgrid[-62:62,-46:46]+.5
    x=x/SCALE
    y=CENTRE-33.12-y/SCALE
    arc=np.maximum(CENTRE-y,0.)
    radius=np.hypot(x,arc)
    top=np.exp(-((y-CENTRE)/.98)**2)
    notch=np.exp(-((radius-8.1)/.94)**2)
    rub=np.exp(-((x-2.4*side)/6.1)**2-((y+1.9)/5.8)**2)
    rng=np.random.default_rng(52137+side)
    grain=rng.standard_normal((31,23))
    paper=np.asarray(Image.fromarray(grain.astype(np.float32)).resize(
        x.shape[::-1],Image.Resampling.BICUBIC))
    edge=np.where(abs(x)>8.,top,notch)
    wear=np.clip(1.+.18*paper,.55,1.48)*edge
    dry=np.exp(-((abs(x)-22.1)/1.5)**2)+np.exp(-((y-BOTTOM-1.8)/2.)**2)
    ink=5.5*wear+3.5*rub-2.45*dry+.66*paper
    rough=102.-20.*wear-18.*rub+2.0*paper+7.*dry
    color=ink[:,:,None]+[30,31,35]
    packing=np.stack((255.-9.*dry,rough,15.*np.ones_like(y)),axis=2)
    normal=np.broadcast_to([128,128,255],packing.shape)
    for layer,values in ((28,packing),(29,color),(30,normal)):
        sheet(a,layer).paste(Image.fromarray(values.round().astype(np.uint8)),
                             (centre[0]-46,centre[1]-62))


def apply(a,sheet,repack):
    b=Batch(a,('Instructor_Panels',F))
    v,n,chart,f=recess()
    for s,uv,count in ((-1,[56,968],45),(1,[1072,1936],41)):
        origin=ORIGIN+[32*s,0.,0.]
        old=(b.v-origin)@FRAME.T
        sel=((abs(old[:,0])<B+.001)&(old[:,1]>=BOTTOM-.001)&(old[:,1]<CENTRE+.001)&
             (old[:,2]<=.001)&(old[:,2]>=-.761)&
             np.all(abs(b.t-[1071,14])<[3.,6.],axis=1))
        take=sel[b.f].all(1)
        assert take.sum()==count,take.sum()
        assert np.max(abs(old[np.unique(b.f[take]),0]))>B-.001
        xy=(chart-[0.,CENTRE-33.12])*[SCALE,-SCALE]
        assert np.all(abs(xy)<[40.,58.])
        contact(a,sheet,uv,s)
        b.replace(take,(v@FRAME+origin,n@FRAME,xy+uv,f),'SATIN_BLACK_PHENOLIC')
    b.end()
