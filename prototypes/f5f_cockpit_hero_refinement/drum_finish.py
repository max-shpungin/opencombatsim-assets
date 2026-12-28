# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""One unbroken enamel on the fitted F-2 drum and engraved centre strip.

Preserve the original engraving and all corners. Match the dark die
from the actual texture, including the normal and roughness. The fill
is a separate swatch because several distant castings use the old black.
"""
import numpy as np
from patina import vacant
from land_stock import groups


def apply(a,sheet,repack):
    from PIL import Image
    vacant(a,'F2_Finishes',1990,1930,32,32)
    for src,dest in [(17,29),(16,28),(15,30)]:
        p=sheet(a,src)
        scale=p.width/2048
        chip=p.crop(tuple(round(i*scale) for i in (1712,1300,1720,1310))).convert('RGB')
        rgb=chip.getpixel((0,0))
        assert len(chip.getcolors())==1,(src,rgb)
        texture=sheet(a,dest)
        assert texture.width==2048 and texture.mode=='RGB'
        texture.paste(Image.new('RGB',(32,32),rgb),(1990,1930))
    for role in ('Pilot','Instructor'):
        node=role+'_Panels'
        key=node,'F2_Finishes'
        v,n,t,f=a.unpack(key)
        q,_,tc,fc=a.unpack((node,'Quadrant_Color_PBR'))
        use=(tc[:,0]>1699)&(tc[:,0]<1889)&(tc[:,1]>1192)
        assert use[fc].all(1).sum()==26
        # Find the continuous casting through the actual engraved boundary.
        seams=q[use]
        ids=np.min(np.linalg.norm(seams[:,None]-v[None],axis=2),axis=0)<.001
        labels=groups(v,f)
        sleeve=np.isin(labels,labels[ids[f].any(1)])
        coat=sleeve&(np.abs(t-[759,12])<3).all(1)[f].all(1)
        assert 180<=coat.sum()<=240,int(coat.sum())
        # Some vertices are shared with the narrow raised rim. Only split
        # those. Keep all split and unsplit positions exact, even at LOD 0.
        x=np.unique(f[coat])
        shared=np.intersect1d(x,np.unique(f[~coat]))
        lookup=np.arange(len(v))
        lookup[shared]=len(v)+np.arange(len(shared))
        f[coat]=lookup[f[coat]]
        v,n,t=(np.vstack([p,p[shared]]) for p in (v,n,t))
        t[lookup[x]]+=[2006-759,1946-12]
        assert np.max(np.abs(t[f[coat]]-[2006,1946]))<=2
        a.put(key,v,n,t,f)
