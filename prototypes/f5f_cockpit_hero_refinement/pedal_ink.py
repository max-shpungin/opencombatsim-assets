# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors


"""Pedal adjustment marking on both curved T grips, T.O. fig. 1-28.

A separate white instruction sits on the pull itself. Keep the fixed
pedestal label, handle envelope, root, pocket, rotation and stroke intact.
Local glTF axes X right, Y out of the pedestal, negative Z up the plate.
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/blender'))
from ocs_mil_std.typography import draw_ms33558_text
from patina import vacant

KEYS=[(prefix+'rudder_pedal_adjust','F2_Finishes') for prefix in ('','Rear_')]
BOX=(1620,598,372,60)
PPM=6
CENTER=np.array([1806.,628.])
TEXT='PULL TO ADJUST'


def paint():
    # The cap height and type weight are inferred from the illustrated
    # proportions. Antialias subtexel edges in the printed coverage.
    _,_,w,h=BOX
    sub=4
    scale=PPM*sub
    y,x=np.indices((sub*h,sub*w))
    ink=np.zeros_like(x,dtype=float)
    draw_ms33558_text(ink,(x+.5-w*sub/2)/scale,(h*sub/2-y-.5)/scale,
                      TEXT,0.,0.,cap_height_mm=3.56,px_per_mm=scale,
                      canvas_w_mm=w/PPM,canvas_h_mm=h/PPM,tracking=.976)
    mask=ink.reshape(h,sub,w,sub).mean((1,3))
    assert not mask[:16].any() and not mask[-16:].any()
    assert not mask[:,:38].any() and not mask[:,-38:].any()
    return mask


def apply(a,sheet,repack):
    from relief_backs import family
    family(a,[k[0] for k in KEYS],'F2_Finishes')
    vacant(a,'F2_Finishes',*BOX)
    ink=paint()
    for layer,base,tint in [(29,[30,31,35],[223,220,203]),
                             (28,[255,102,15],[255,145,0]),
                             (30,[128,128,255],[128,128,255])]:
        im=sheet(a,layer)
        assert tuple(im.getpixel((1104,14)))==tuple(base)
        rgb=base+ink[:,:,None]*(np.asarray(tint)-base)
        im.paste(Image.fromarray(np.rint(rgb).astype('uint8')),BOX[:2])
    for key in KEYS:
        v,n,t,f=a.unpack(key)
        # Split only UV corners along the outside of the two central
        # strips on the wide part of the pull. Do not bridge UV islands.
        face=((abs(v[:,0])<26.01)&(n[:,1]>.85)&(t[:,0]>1000))[f].all(1)
        ids,idx=np.unique(f[face],return_inverse=True)
        assert face.sum()==16 and len(ids)==15
        uv=CENTER+v[ids][:,[0,2]]*PPM
        y,x=np.where(ink>0)
        assert x.min()+BOX[0]>uv[:,0].min()+8 and x.max()+BOX[0]<uv[:,0].max()-8
        assert max(abs(y+.5-BOX[3]*.5))<2.9*PPM-3
        original=v[f]
        f[face]=len(v)+idx.reshape(-1,3)
        new=np.vstack((v,v[ids]))
        assert np.array_equal(original,new[f])
        repack(a,key,new,np.vstack((n,n[ids])),np.vstack((t,uv)),f,np.ones(len(f),bool))
