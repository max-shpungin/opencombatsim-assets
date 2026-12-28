# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Seat the four console rails' AJ5 studs on their own formed washers.

Use the existing MS25212 hole centres, installed rail slopes and AJ5 heads.
Dimensions follow ocs_mil_std/specs/panels_dzus_ms25212.toml. The folded
steel ear and its rubbed black finish are estimates from owner view 20.
Local distances in mm.
"""
import numpy as np
from consolework import coat
from generate import unit
from tread import bell, smooth


def ferrule(a,sheet):
    # Separate island for the entire washer. Its outside edge crosses the
    # acrylic chamfer, so none of the metal relies on the lightplate UVs.
    # Keep the dark fillet just beyond the old low-resolution impression.
    y,x=np.indices((120,120))
    r=np.hypot(x-60,y-60)/8
    lip=bell((r-5.32)/.21)
    groove=bell((r-4.75)/.14)
    land=smooth((r-4.58)/.32)*smooth((5.62-r)/.22)
    shade=32+38*land+38*lip-17*groove
    coat(a,sheet,(8,932),shade[:,:,None]+[0,3,5],142-39*land-17*lip,
         69+118*land,229-92*groove+26*land,.19*land+.10*lip-.24*groove)
    # A separate developed strip follows the two bends down to the rail.
    y,x=np.indices((56,120))
    fold=bell((y-10)/2.5)
    bottom=smooth((y-22)/20)
    shade=42+26*fold-19*bottom
    coat(a,sheet,(8,1060),shade[:,:,None]+[0,3,6],135-30*fold+19*bottom,
         105+56*fold,255-81*bottom,.13*fold)


def pressing():
    # Circumscribe the 11.20 mm ferrule. The shoulder finishes under
    # the start of the chamfer (2.6225 mm from the spindle). Fold the
    # rolled nose into the rail. Maintain a true circular outer flange.
    angle=np.deg2rad(np.arange(-3,13)*22.5)
    ring=5.94*np.c_[np.cos(angle),np.sin(angle)]
    edge=np.roll(ring,-1,axis=0)-ring
    assert np.min((ring*unit(edge)[:,::-1]*[1,-1]).sum(1))>5.6
    top=np.c_[ring,np.zeros(len(ring))]
    side=np.vstack([top[:7],[3.61,-2.32,-4.85],[3.61,2.32,-4.85]])
    folds=np.array([[0,7,1],[1,7,2],[2,7,3],[3,7,8],[3,8,4],[4,8,5],[5,8,6]])
    p,q,r=side[folds].transpose(1,0,2)
    normals=unit(np.cross(q-p,r-p))
    # Shared normals across the two radiused bends, hard at the flat seat.
    returns=np.zeros_like(side)
    for j in range(3):
        np.add.at(returns,folds[:,j],normals)
    xyz=np.vstack([top,side])
    normal=np.vstack([np.tile([0,0,1],(len(top),1)),unit(returns)])
    uv=np.vstack([[68.5,992.5]+ring*[8,-8],
                  np.c_[np.linspace(16,118,7),np.full(7,1070)],[45,1106],[89,1106]])
    fan=np.array([[0,j,j+1] for j in range(1,len(top)-1)])
    return xyz,normal,uv,np.vstack([fan,len(top)+folds])


def apply(a,sheet,repack):
    # Keep the complete island and its gutters off other finish charts.
    for key in a.parts:
        if isinstance(key,tuple) and key[1]=='F2_Finishes':
            _,_,coords,tris=a.unpack(key)
            bounds=coords[tris]
            assert not ((bounds.min(1)<[128,1116]).all(1)&(bounds.max(1)>[8,932]).all(1)).any(),key
    ferrule(a,sheet)
    xyz,normal,uv,patch=pressing()
    for station,count in (('Pilot_Panels',68),('Instructor_Panels',56)):
        hardware=station,'F2_hardware_Paint_PBR'
        key=station,'F2_Finishes'
        h,d,u,g=a.unpack(hardware)
        v,n,t,f=a.unpack(key)
        centre=np.linalg.norm(u-[1544.5,104.5],axis=1)<.001
        rail=np.abs(np.abs(np.abs(h[:,0])-355)-136.525/2)<.001
        studs=np.flatnonzero(centre&rail)
        assert len(studs)==count
        gone=np.zeros(len(f),bool)
        positions=[]
        normals=[]
        fresh=[]
        drop=np.zeros(len(g),bool)
        for i in studs:
            up=d[i]
            across=np.array([np.sign(h[i,0]-355*np.sign(h[i,0])),0,0])
            basis=np.array([across,np.cross(up,across),up])
            origin=h[i]-1.15*up
            # Isolate the old pressed tab or box ferrule, including its
            # reversed inside strips. No part of the plate is removed.
            x,y,z=((v-origin)@basis.T).T
            old=(abs(x)<6)&(abs(y)<6)&(z<.1)&(z>-5.6)
            remove=old[f].all(1)
            assert remove.sum()==6 or 20<=remove.sum()<=28
            assert not (gone&remove).any()
            gone|=remove
            # The breaker decks are 0.405 mm below their old head rims.
            # Leave a 0.10 mm flange proud on all four runs. Carry the
            # original slot at its installed angle, without rescaling it.
            breaker=(t[f[remove],0]<400).all()
            lift=.10-(.405 if breaker else 0.)
            head=(g==i).any(1)
            ids=np.unique(g[head])
            assert len(ids)==11 and not np.isin(ids,g[~head]).any()
            h[ids]+=up*lift
            if abs(h[i,0])<355:
                # Exposed inner heads have individual clocking. Interpolate
                # the original 16 texels/mm screw chart on a circular crown.
                rim=ids[ids!=i]
                r=h[rim]-h[i]+1.15*up
                matrix=np.linalg.lstsq(u[rim]-u[i],r,rcond=None)[0]
                theta=np.arange(16)*np.pi/8
                xy=np.c_[np.cos(theta),np.sin(theta)]*76
                radial=xy@matrix
                assert np.allclose(np.linalg.norm(radial,axis=1),4.75,atol=.001)
                crown=unit(up+.109*radial)
                fresh.append(np.vstack([np.r_[h[i],up,u[i]],
                             np.c_[h[i]-1.15*up+radial,crown,u[i]+xy]]))
                drop|=head
            positions.append(origin+up*lift+xyz@basis)
            normals.append(normal@basis)
        assert not np.isin(f[gone],f[~gone]).any()
        extra=np.vstack(fresh)
        idx=np.arange(1,17)
        fan=np.c_[np.zeros(16,int),idx,np.roll(idx,-1)]
        heads=(fan+17*np.arange(len(fresh))[:,None,None]).reshape(-1,3)
        tri=extra[heads,:3]
        flip=(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])*extra[heads[:,0],3:6]).sum(1)<0
        heads[flip]=heads[flip,::-1]
        repack(a,hardware,np.vstack([h,extra[:,:3]]),np.vstack([d,extra[:,3:6]]),
               np.vstack([u,extra[:,6:]]),g,~drop,(a.parts[hardware]['extras']['source_runs'][0][0],heads+len(h)))
        faces=patch+len(v)+len(xyz)*np.arange(count)[:,None,None]
        repack(a,key,np.vstack([v,*positions]),np.vstack([n,*normals]),
               np.vstack([t,np.tile(uv,(count,1))]),f,~gone,
               ('Black oxide steel',faces.reshape(-1,3)))
