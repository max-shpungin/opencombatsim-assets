# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Rolled lips and flush white inlays of both arresting-hook guards.

Follow the installed F-2 keeper in f2_emergency. Keep the exact end
positions and section widths. Aged blue-black finish, lip radius and
individual contact patches are estimates based on owner 07.
"""
from collections import Counter
import numpy as np
from PIL import Image
from generate import unit
from quadrants import Batch,F,join
from patina import vacant
from tread import bell,field,smooth

ORIGIN=(1608,512)
WIDTH=96
HEIGHT=22
R=23.2
M=11


def patina(a,sheet):
    vacant(a,F,*ORIGIN,WIDTH,4*HEIGHT)
    y,x=np.indices((HEIGHT,WIDTH))+.5
    for j in range(4):
        drift=field(x,y,7.,1897+j*17)
        dust=field(x,y,1.6,2641+j*11)
        turn=bell((abs(y-11)-2.45)/1.54)
        thumb=bell((x-[25,64,53,34][j])/24.)
        polish=turn*(.35+.8*thumb+.18*drift)
        nick=smooth(2.2*dust+1.1*drift-1.4)*turn
        lip=bell((abs(x-48)-41.)/2.4)
        occlusion=35.*smooth((abs(y-11)-5.3)/2.1)
        value=32.+1.28*drift+.74*dust+5*polish+2*lip+11*nick
        rgb=value[:,:,None]+[0.,2.,4.]
        orm=np.stack([255.-occlusion,144.-22.*polish-9*lip+3*drift-9.*nick,
                      65.+19.*polish+29.*nick],axis=2)
        for layer,pic in ((29,rgb),(28,orm),(30,np.broadcast_to([128,128,255],rgb.shape))):
            data=np.clip(np.rint(pic),0,255).astype('uint8')
            sheet(a,layer).paste(Image.fromarray(data),(ORIGIN[0],ORIGIN[1]+j*HEIGHT))


def lip(center,sign,tile):
    far=18.8 if sign>0 else 14.45
    z=np.array([0.,0.,1.])
    spans=np.linspace(-1.,1.,M+1)
    def arch(width,low,high,depth):
        angle=spans*np.arcsin(width/R)
        c,s=np.cos(angle),np.sin(angle)
        tangent=sign*np.c_[c,-s,s*0]
        p=[center+np.c_[sign*R*s,sign*(row+R*(c-1)),s*0.+depth] for row in (low,high)]
        return p,tangent
    base,b=arch(10.65,11.48,18.72,4.93)
    shoulder,c=arch(10.51,11.48,16.34,far-.65)
    peak,h=arch(10.17,12.16,15.78,far)
    inlay,_=arch(9.35,13.38,14.44,far)
    paper=np.tile(z,(M+1,1))
    ix=np.arange(M)
    right=ix+M+1
    tri=np.vstack([np.c_[ix,ix+1,right],np.c_[ix+1,right+1,right]])
    charts=ORIGIN+np.array([0.,tile*HEIGHT])
    def row(x,level):
        return charts+np.c_[48.+3.82*sign*(x[:,0]-center[0]),np.full(len(x),level)]
    body=[]
    levels=[[3.8,7.1,9.4,10.55],[18.2,14.9,12.6,11.45]]
    for j,face in enumerate((1,-1)):
        p,q,r,s=[pair[j] for pair in (base,shoulder,peak,inlay)]
        root=face*unit(np.cross(b,q-p))
        tangent=face*unit(np.cross(c,q-p))
        fold=face*unit(np.cross(c,r-q))
        rim=face*unit(np.cross(h,r-q))
        heel=unit(1.62*tangent+fold)
        edge=unit(.43*rim+z)
        course=[p,q,r,s]
        normals=[root,heel,edge,paper]
        uv=[row(i,l) for i,l in zip(course,levels[j])]
        for i in range(3):
            body.append((np.vstack(course[i:i+2]),np.vstack(normals[i:i+2]),
                         np.vstack(uv[i:i+2]),tri[:,::face]))
    for j in range(3):
        for end,flip in ((0,-1),(-1,1)):
            p,q=(base,shoulder,peak,inlay)[j:j+2]
            e=np.array([p[0][end],p[1][end],q[0][end],q[1][end]])
            cap=np.array([[0,1,2],[1,3,2]])[:,::flip]
            a,b,c=e[cap[0]]
            normal=unit(np.cross(b-a,c-a))
            if j<2:
                side=-1 if not end else 1
                sample=charts+np.array([[48+side*x,y] for x in ((40,42) if j==0 else (42,44))
                                        for y in (8.,14.)])
            else:
                sample=np.array([row(e[k:k+1],levels[k%2][j+k//2])[0] for k in range(4)])
            body.append((e,np.tile(normal,(4,1)),sample,cap))
    mark=(np.vstack(inlay),np.vstack([paper,paper]),
          np.vstack([[1514.,10.+9*j]+np.c_[3*(np.arange(M+1)%2),0*spans] for j in range(2)]),tri)
    skin=join(*body)
    # The only open contour sits inside the fixed base plate. No free
    # edge, extra card, reverse face or crack at the two inlay boundaries.
    pts,_,_,f=join(skin,mark)
    xyz,ids=np.unique(pts,axis=0,return_inverse=True)
    f=ids.ravel()[f]
    edges=Counter(zip(f.ravel(),np.roll(f,-1,axis=1).ravel()))
    assert all(v==1 for v in edges.values())
    free=[e for e in edges if e[::-1] not in edges]
    assert len(free)==2*(M+1)
    assert np.all(abs(xyz[np.array(free),2]-center[2]-4.93)<1.e-6)
    return skin,mark


def apply(a,sheet,repack):
    patina(a,sheet)
    for j,(station,center) in enumerate((('Pilot',[-278,-285,-700]),('Instructor',[-244,-356,-700]))):
        b=Batch(a,(station+'_Fittings',F))
        x,y,z=(b.v-center).T
        area=(abs(x)<10.66)&(abs(y)>8.85)&(abs(y)<19)&(z>4.91)&(z<18.81)
        roles=np.repeat(*zip(*b.runs))
        pieces=[lip(center,s,2*j+i) for i,s in enumerate((-1,1))]
        for i,label in enumerate(('Blue black anodized edges','FS_37875_INSIGNIA_WHITE')):
            keep=area[b.f].all(1)&(roles==label)
            assert keep.sum()==(168 if i==0 else 28)
            b.replace(keep,join(*(p[i] for p in pieces)),label)
        b.end()
