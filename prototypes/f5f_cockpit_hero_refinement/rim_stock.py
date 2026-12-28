# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 fixed console rail hardware in local glTF millimetres.

Develop the slot, recessed land and turned lip on the same continuous
cap. Keep the fitted centre, drive angle, ear, 11.20 mm seat and thickness.
The dome rolls 0.215 mm higher than the original cone at the slot rim.
The black oxide valley and annular highlight are relief, not extra shells.
"""
import numpy as np
from PIL import Image
import plinth
from generate import unit
from tread import indexed, bell, smooth

SLOT=np.array([1544.5,104.5])


def turn(a,sheet):
    # Nothing except a cap may use the flat space outside the head.
    for k in a.parts:
        if not isinstance(k,tuple) or k[1]!=plinth.H:
            continue
        _,_,uv,f=a.unpack(k)
        tri=uv[f]
        q=tri[((tri.min(1)<SLOT+101).all(1))&((tri.max(1)>SLOT-101).all(1))]
        if len(q):
            assert k[0] in ('Pilot_Panels','Instructor_Panels')
            assert np.linalg.norm(q-SLOT,axis=2).max()<93.45
    # Work only outside the original 4.75 mm radius. Original markings,
    # clocking and slot normals are untouched. The rolled steel follows
    # the full slotted area at 16 texels/mm, including the outside fold.
    y,x=np.indices((201,201))-100
    r=np.hypot(x,y)
    lip=bell((r-85.1)/3.0)
    land=smooth((r-78)/4)*smooth((90-r)/3.2)
    groove=bell((r-78)/2.25)
    shade=33+33*land+48*lip-19*groove
    albedo=shade[:,:,None]+[0,3,5]
    orm=np.stack((248-93*groove,133-30*land-14*lip+31*groove,95+69*land),axis=2)
    # The crown slopes outwards. Tip the annulus back to the flat with
    # the tangent response and cut the groove through the rolled shoulder.
    dy,dx=np.gradient(.24*land+.12*lip-.21*groove)
    ax=2.05*dx+.40*x/np.maximum(1,r)
    ay=2.05*dy+.40*y/np.maximum(1,r)
    norm=128+127*unit(np.stack((-ax,ay,np.ones_like(dx)),axis=2))
    region=1444,4,1645,205
    for im,art in [(2,albedo),(1,orm),(0,norm)]:
        p=sheet(a,im)
        tile=p.crop(region)
        w=smooth((r-76.05)/1.85)[:,:,None]
        source=np.asarray(tile.convert('RGB'))
        values=np.rint(w*art+(1-w)*source).clip(0,255).astype('uint8')
        if im==2:
            indexed(tile,values,0,0)
            values=tile
        else:
            values=Image.fromarray(values)
        p.paste(values,region)
        assert np.array_equal(source[r<76],np.asarray(p.crop(region).convert('RGB'))[r<76])


def apply(a,sheet,repack):
    die=plinth.pressing()[0][:12]
    for node,count in [('Pilot_Panels',64),('Instructor_Panels',52)]:
        key=node,plinth.F
        v,n,t,f=a.unpack(key)
        mask=((t[:,0]>8)&(t[:,0]<128)&(t[:,1]>932)&(t[:,1]<1052))[f].all(1)
        assert mask.sum()==10*count
        assert not np.isin(f[mask],f[~mask]).any()
        plate=v[np.unique(f[mask])]
        hkey=node,plinth.H
        h,d,u,g=a.unpack(hkey)
        rail=abs(abs(abs(h[:,0])-355)-68.2625)<.001
        poles=np.flatnonzero((np.linalg.norm(u-SLOT,axis=1)<.001)&rail)
        assert len(poles)==count
        new=[]
        drop=np.zeros(len(g),bool)
        for i in poles:
            up=d[i]
            across=np.array([np.sign(h[i,0]-355*np.sign(h[i,0])),0.,0.])
            basis=np.array([across,np.cross(up,across),up])
            origin=h[i]-1.15*up
            ids=(g==i).any(1)
            rim=np.unique(g[ids])
            rim=rim[rim!=i]
            assert len(rim) in (10,16) and len(rim)==ids.sum()
            assert not drop[ids].any()
            drop|=ids
            clock=np.linalg.lstsq(h[rim]-origin,u[rim]-SLOT,rcond=.001)[0]
            ring=die@basis
            uv=ring@clock
            assert np.max(abs(np.linalg.norm(uv,axis=1)-93.44))<.002
            assert np.max(abs((h[rim]-origin)@clock+SLOT-u[rim]))<.002
            # Keep the existing boundary bit-for-bit even if it has
            # had an earlier float32 round trip.
            delta=np.linalg.norm((ring+origin)[:,None]-plate[None],axis=2)
            assert delta.min(1).max()<.001
            outer=plate[delta.argmin(1)]
            rows=np.vstack((np.r_[h[i],up,SLOT],np.c_[outer,unit(up+.109*ring),uv+SLOT]))
            new.append(rows)
        A=np.vstack(new)
        j=np.arange(1,13)
        fan=np.c_[np.zeros(12,int),j,np.roll(j,-1)]
        patch=(fan+13*np.arange(count)[:,None,None]).reshape(-1,3)
        tri=A[patch,:3]
        area=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        assert (area*A[patch[:,0],3:6]).sum(1).min()>10
        repack(a,key,v,n,t,f,~mask)
        repack(a,hkey,np.vstack((h,A[:,:3])),np.vstack((d,A[:,3:6])),np.vstack((u,A[:,6:])),
               g,~drop,(a.parts[hkey]['extras']['source_runs'][0][0],patch+len(h)))
        print('Slotted console caps',node,count,'saving',int(mask.sum()+drop.sum()-len(patch)))
    turn(a,sheet)
