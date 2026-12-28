# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Rolled edges on panel-light and APQ selector skirts.

Reform the 0.41 x 0.49 mm arris as a radiused top edge. Keep
the panel contact radius, clocking, pilot pointer, stems and control
travel. Dimensions and normals are local to the knob (mm, glTF).
"""
import numpy as np
from quadrants import Batch, F, join
from structure import unit
from land_stock import zip_sectors


def die(base,x):
    use=(np.abs(base.t[:,0]-x)<38)&(np.abs(base.t[:,1]-572)<38)
    mask=use[base.f].all(1)
    assert np.array_equal(mask,use[base.f].any(1))
    assert not mask[base.runs[0][1]:].any()
    v=base.v[use]
    h=v[:,1].max()
    r=np.linalg.norm(v[:,[0,2]],axis=1)
    outer=r.max()
    edge=r[v[:,1]==h].mean()
    foot=r[v[:,1]<.001].mean()
    assert np.allclose(r,np.where(v[:,1]<.001,foot,np.where(v[:,1]==h,edge,outer)),atol=.0001)
    assert abs(outer-edge-.41)<.001 and np.max(abs(v[:,1].min()))<.001
    old=(base.t[use]-[x,572])
    assert np.allclose(old/np.linalg.norm(old,axis=1)[:,None],v[:,[0,2]]/r[:,None],atol=1e-4)

    # Keep the original lower radius. Increase the angular
    # resolution on the top roll. The base stays a little inside it.
    m,n=(18,24) if outer>=11 else (16,20)
    start=np.arctan2(v[0,2],v[0,0])
    def ring(k,y,R,u,tilt):
        angle=start+2*np.pi*np.arange(k)/k
        radial=np.c_[np.cos(angle),0*angle,np.sin(angle)]
        return (radial*R+[0,y,0],
                unit(radial+[0,np.tan(np.deg2rad(tilt)),0]),
                [x,572]+u*radial[:,[0,2]])
    lo=ring(m,0,foot,37,-10)
    hi=ring(n,h,outer-.068,32.25,36)
    faces=[]
    for tri in zip_sectors(m,n):
        faces.append([m+i%n if j else i%m for j,i in tri])
    shell=(*(np.vstack([aa,bb]) for aa,bb in zip(lo,hi)),np.array(faces)[:,::-1])
    # The rim has separate top and wall normals. Use one central pole
    # for an even top highlight and the existing central finish.
    v,d,t=ring(n,h,outer-.068,30,69)
    top=(np.vstack([v,[0,h,0]]),np.vstack([d,[0,1,0]]),np.vstack([t,[x,572]]),
         np.array([[n,(j+1)%n,j] for j in range(n)]))
    pts,normal,uv,tri=join(shell,top)
    q=pts[tri]
    side=unit(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    products=(side[:,None]*normal[tri]).sum(2)
    assert products.max(1).min()>.75 and products.min()>.45,products.min()
    base.replace(mask,(pts,normal,uv,tri),0)
    base.end()
    return int(mask.sum()-len(tri))


def glaze(a,sheet,cx):
    # Lead out onto the rim of the top chart. The nearly vertical
    # wall uses the next strip of the same polished plastic.
    y,x=np.mgrid[-42:42,-42:42]+.5
    r=np.maximum(.5,np.hypot(x,y))
    gain=np.exp(-((r-29.42)/1.32)**2)
    direction=unit(np.stack((x/r,-y/r,np.zeros_like(x)),axis=-1))
    target=unit(.25*gain[:,:,None]*direction+[0,0,1])
    rect=(cx-42,530,cx+42,614)
    from PIL import Image
    im=sheet(a,30)
    tile=np.asarray(im.crop(rect)).copy()
    zone=(r>26.5)&(r<31.37)
    tile[zone]=np.clip(128+127*target[zone],0,255).round().astype('uint8')
    im.paste(Image.fromarray(tile),rect)


def apply(a,sheet,repack):
    total=0
    for x,name in enumerate(('radar_mode_knob','ale40_chaff_knob','ale40_flare_knob',
                             'rudder_trim_knob','lighting_console_knob','canopy_defog_knob')):
        k=name,F
        shared=[p for key,p in a.parts.items() if p['indices']==a.parts[k]['indices']]
        glaze(a,sheet,54+105*x)
        total+=len(shared)*die(Batch(a,k),54+105*x)
    print('Selector skirt savings',total,flush=True)
