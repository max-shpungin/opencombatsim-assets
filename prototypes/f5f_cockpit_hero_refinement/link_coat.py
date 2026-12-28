# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Working metal on both canopy linkages and the pilot bulkhead.

Retain the analytic bores, hex drive, rolls, return thickness and
running gaps. The existing broad web and much smaller machined lands
need different sampling rates. Coordinates in local glTF millimetres.
"""
import numpy as np
from structure import SHELL,unit
from stay_hardware import LINKS
from rail_support import DRIVE
from tread import bell,indexed,smooth


def patch(a,sheet,x,y,shade,rough,metal,ao,z,base=(0,4,5)):
    cy,cx=np.gradient(z)
    normal=128+127*unit(np.stack([-cx,cy,np.ones_like(cx)],axis=2))
    orm=np.stack(np.broadcast_arrays(ao,rough,metal,z)[:3],axis=2)
    for layer,art in ((21,normal),(22,orm),(23,shade[:,:,None]+base)):
        indexed(sheet(a,layer),np.clip(np.rint(art),0,255).astype('uint8'),x,y)


def grain(x,y):
    # A light lengthwise draw in the nickel. Avoid toggling between
    # discrete levels of gloss at every column in the long web.
    return (np.sin(.81*x+.041*y)+.59*np.cos(1.37*x-.028*y)+
            .85*np.sin(.27*x+.051*y)+.52*np.cos(1.98*x+.049*y))


def machine(a,sheet):
    for key in a.parts:
        if not isinstance(key,tuple) or key[1]!=SHELL:
            continue
        t,f=a.unpack(key)[2:]
        bounds=t[f]
        assert not (((bounds.min(1)<[1660,2048])&
                     (bounds.max(1)>[1366,1858])).all(1)).any(),key
    # A single response across the shared web under both tips. Reduce
    # the existing coarse brush variation to about one base-colour level.
    y,x=np.indices((530,40))
    along=smooth((y-105.)/34)*smooth((478.-y)/30)
    draw=grain(x,y)*along
    patch(a,sheet,317,1092,110+.91*draw,128.,110.,255.,.005*draw)
    # 4 px/mm about the 5.45 mm journal instead of 1.1 across.
    y,x=np.indices((190,142))
    x,y=(x-70.5)/4,(y-80.5)/4
    radius=np.hypot(x,y)
    angle=np.arctan2(y,x)
    wear=1+.09*np.cos(3*angle)+.11*np.sin(7*angle)
    root=bell((radius-9.53)/.34)
    seat=bell((radius-6.41)/.75)
    inner=1-smooth((radius-5.78)/.85)
    face=1-smooth((radius-8.66)/.64)
    rim=bell((radius-8.53)/.38)
    furrow=bell((radius-7.5)/.21)
    draw=grain(x*3,y*3)*smooth((18-abs(y))/8)
    luma=110+.77*draw-61*root+48*face-45*inner-28*seat+36*rim*wear-20*furrow
    patch(a,sheet,1366,1858,luma,128-21*face+14*seat-26*rim,
          110+71*face+20*rim,255-87*root-97*seat-31*furrow,
          -.49*root+.65*face-.51*inner-.18*furrow+.31*rim)
    # Retaining tail. The cap is separate from the ring-shaped seat.
    y,x=np.indices((90,152))
    radius=np.hypot(x-75.5,y-44.5)/4.6
    inner=smooth((5.18-radius)/.68)
    slot=bell((radius-5.25)/.28)
    light=bell((radius-6.02)/.35)
    fall=smooth((radius-6.62)/.8)
    luma=157-36*inner-100*slot+32*light-98*fall+1.25*grain(x,y)
    patch(a,sheet,1508,1858,luma,107+33*fall-13*light,187-46*fall,
          255-105*slot-60*fall,.36*inner+.31*light-.48*slot-.23*fall,(4,3,-3))
    # Shoulder, turned edge and back of the hardware. Preserve the
    # distinct plated flats. Use subdued reflections on the narrow edges.
    y,x=np.indices((300,34))
    crown=smooth((y-2)/7)*smooth((44-y)/7)
    flat=smooth((y-52)/7)*smooth((95-y)/6)
    bead=smooth((y-103)/7)
    patch(a,sheet,733,1700,162+1.1*grain(x,y)+14*crown-30*flat-32*bead,
          102+20*bead,181-44*bead+20*crown,255.,0.*x,(4,3,-3))
    # Unperforated field beneath the cross-heads on the bent frame.
    y,x=np.indices((100,152))
    patch(a,sheet,1508,1948,91+.51*grain(x,y),146.,36.,255.,0.*x,(0,8,14))


def heads(a,repack):
    key='Intercockpit_Bulkhead',SHELL
    v,n,t,f=a.unpack(key)
    take=((t[:,0]>523)&(t[:,0]<565)&(t[:,1]>1079)&(t[:,1]<2040))
    faces=f[take[f].all(1)]
    assert len(faces)==20 and take[f].any(1).sum()==20
    # Locate each old mark on the actual plane. The shank of the
    # station-end screw lies below the overlaid mounting bracket.
    blocks=[]
    tris=[]
    angle=np.arange(8)*np.pi/4
    for j in range(10):
        target=np.r_[544,1128+96*j]
        for s in (0,-1,1):
            if (s and j>1) or (not s and j in (0,9)):
                continue
            group=faces[np.sign(v[faces,0].mean(1))==s] if s else faces
            group=group[(np.ptp(v[group,0],1)>300)==(s==0)]
            at=t[group]
            uvw=np.linalg.solve(np.concatenate([at,np.ones((*at.shape[:2],1))],
                                 axis=2).transpose(0,2,1),np.tile(np.r_[target,1.],(len(group),1))[:,:,None])[:,:,0]
            best=np.argmax(uvw.min(1))
            assert uvw[best].min()>-.0001
            geom=v[group[best]]
            center=uvw[best]@geom
            basis=np.linalg.solve(np.diff(at[best],axis=0),np.diff(geom,axis=0))
            ax=unit(basis[0])
            norm=unit(np.cross(*basis))
            if norm@n[group[best]].mean(0)<0:
                norm=-norm
            right=np.cross(norm,ax)
            # Keep each disc on one plane, clear of the rolled corner.
            radial=np.outer(np.cos(angle),ax)+np.outer(np.sin(angle),right)
            radius=3.72 if not s else 3.44
            theta=angle+j*2.39996+.62*s
            clock=np.c_[np.cos(theta),-np.sin(theta)]
            cap=np.c_[center+radius*radial,unit(norm+.071*radial),DRIVE+111*clock]
            mid=np.r_[center+.245*norm,norm,DRIVE]
            k=np.arange(1,9)
            tris.append(np.c_[k*0,k,np.roll(k,-1)]+len(v)+9*len(blocks))
            blocks.append(np.vstack([mid,cap]))
    assert len(blocks)==12
    t[take]=[1584,1998]+(t[take]-[544,1560])*[2.8,.083]
    block=np.vstack(blocks)
    run,=a.parts[key]['extras']['source_runs']
    repack(a,key,np.vstack([v,block[:,:3]]),np.vstack([n,block[:,3:6]]),
           np.vstack([t,block[:,6:]]),f,np.ones(len(f),bool),(run[0],np.vstack(tris)))


def apply(a,sheet,repack):
    machine(a,sheet)
    for name in (*LINKS,'TandemCanopy_Clamshell'):
        key=name,SHELL
        v,n,t,f=a.unpack(key)
        if name in LINKS:
            ids=((abs(t[:,0]-337)<22)&(abs(t[:,1]-1134)<44))
            assert ids.sum()==212 and ids[f].all(1).sum()==212
            t[ids]=[1437.,1939.]+(t[ids]-[337,1134])*[4/1.1,4/1.95]
            assert np.all(t[ids].min(0)>[1370,1862]) and np.all(t[ids].max(0)<[1503,2042])
        else:
            ids=(abs(t[:,0]-750)<18)&(abs(t[:,1]-1670)<25)
            assert ids.sum() in (28,48) and ids[f].all(1).sum()==ids.sum()-4
            t[ids]=[1584,1903]+(t[ids]-[750,1670])*(4.6/1.65)
        a.put(key,v,n,t,f)
    heads(a,repack)
