# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors


"""Restore the F-2 instructor footwell corner uprights.

Use the exact six folds from the tandem installation in
tub_canopy_pedals.build_tub. The lower return turns toward the cabin
centre by 15 mm to meet the existing chine. Coordinates are RFU mm.
"""
import numpy as np
from structure import Form,unit,X,Y,Z,TRIM,cell,run,rfu
from cheekwork import triangulate


def folded(side):
    profile=[]
    for y,d in ((993.5,6),(996.5,1),(1000.5,0),(1021.5,0),(1025.5,1),(1028.5,6)):
        contour=[(391+d,-767),(391+d,-251),(393+d,-244),(400+d,-239),
                 (420,-239),(423,-242),(423,-267),(427,-275),(436,-281),
                 (436,-695),(396,-806),(376+d,-806)]
        profile.append([[side*x,y,z] for x,z in contour])
    return np.array(profile)


def fit(post,side):
    x,y,z=post.p.T
    match=(side*x>369)&(y>992)&(y<1029)&(post.uv[:,0]>1792)&(post.uv[:,1]<249)
    hits=post.drop(match,12,95)
    assert np.array_equal(hits,match[post.f].any(1))
    p=folded(side)
    # Each removed corner must be represented at the original location.
    orig=post.p[np.unique(post.f[hits])]
    delta=np.linalg.norm(orig[:,None]-p.reshape(-1,3)[None],axis=2)
    assert delta.min(1).max()<.001,(side,orig[delta.min(1)>.001])
    first=len(post.fresh)
    for j,sign in ((0,-1),(-1,1)):
        q=p[j]
        xz=q[:,[0,2]]
        uv=cell(TRIM,(xz-[side*404,-524])*[1.5,.396])
        post.piece(q,sign*Y,uv,triangulate(xz))
    # One continuous radius on the inner edge and both shoulders.
    # Keep the long faces straight where the return meets the pressure skin.
    for i in range(p.shape[1]):
        j=(i+1)%p.shape[1]
        q=p[:,[i,j]]
        edge=q[:,1]-q[:,0]
        transverse=unit(np.cross(edge,Y))*side
        if i in (0,1,2,11):
            tangent=unit(np.gradient(q,axis=0))
            n=side*unit(np.cross(edge[:,None],tangent))
            n[2:4]=transverse[2:4,None]
            n[0]=unit(n[0]-.60*Y)
            n[-1]=unit(n[-1]+.60*Y)
        else:
            n=transverse[:,None]
        uv=np.stack(np.meshgrid([1814.,1942.],[14.,35.,62.,187.,214.,233.]),axis=-1)
        post.grid(q,n,uv)
    # Both mitres close the same body with opposite directed half edges.
    f=np.vstack(post.fresh[first:])-len(post.p)
    new=np.vstack(post.pieces)[:,:3]
    idx=np.unique(new,axis=0,return_inverse=True)[1].ravel()[f]
    edges=np.vstack([np.roll(idx,j,axis=1)[:,:2] for j in range(3)])
    assert len(np.unique(edges,axis=0))==len(edges)==420
    assert np.all(np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)[1]==2)
    print('Corner upright',side,'restored',len(f)-hits.sum())


def apply(a,sheet,repack):
    post=Form(a,'CockpitTub_Rear')
    for side in (-1,1):
        fit(post,side)
    post.finish(a,repack)
