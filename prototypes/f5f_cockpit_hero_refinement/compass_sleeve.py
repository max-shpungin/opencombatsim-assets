# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Restore turned highlights at the compass toggle and its swivel, glTF mm."""
import numpy as np
from turning import solid, endcap

BOW='WindscreenBow_Front','E3_shell_Paint_PBR'
STEM='CompassLight_Front',BOW[1]


def apply(a,sheet,repack):
    node=next(item for item in a.doc['nodes'] if item.get('name')==STEM[0])
    pivot=np.array(node['translation'])*1000
    assert node['extras']['ocs_range_deg']==34
    v,n,t,f=a.unpack(STEM)
    assert abs(v[:,2].min())<.001 and abs(v[:,2].max()-17.256)<.001
    assert abs(np.linalg.norm(v[:,:2],axis=1).max()-3.05)<.001
    # Preserve the socket, direction, widest turned diameter and the
    # little flat at the extreme end. Round the junction around it.
    stem=[(1.8,0.,-2.52),(2.07,6.125,-3.9),(3.05,16.1275,1.),
          (2.858,16.745,48.),(1.891,17.256,84.)]
    toggle=solid([12,14,18,18,16],stem,[0.,0.,0.],[893,123])
    toggle=endcap(toggle,16,[893,123])
    p,m,u,g=endcap(toggle,12,[893,123],back=True)
    name,=[row[0] for row in a.parts[STEM]['extras']['source_runs']]
    repack(a,STEM,p,m,u,f,np.zeros(len(f),bool),(name,g))

    v,n,t,f=a.unpack(BOW)
    x,y,z=(v-pivot).T
    side=((np.hypot(x,y)<5.96)&(z>-2.35)&(z<.321))[f].all(1)
    assert side.sum()==84
    # The plated ring sits 0.10 mm into the original hex nut. Its
    # rounded shoulder turns down into a dark seat at the same pivot.
    profile=[(5.955,-2.30,0.),(5.955,-.48,10.),
             (5.66,-.108,65.),(3.61,.32,106.),(2.32,-1.80,156.)]
    q,h,w,j=solid([20,20,20,20,16],profile,pivot,[893,123])
    # Split the UVs and normals at the inner corner. With the toggle
    # inclined fully the deepest point on its foot still clears the cone.
    inner=q[-16:]
    seat=np.vstack([inner,pivot])
    uv=(seat[:,:2]-pivot[:2])*[13,-13]+[640,128]
    norms=(seat-pivot)*[.77/2.32,.77/2.32,0]+[0,0,1]
    norms/=np.linalg.norm(norms,axis=1)[:,None]
    i=np.arange(16)
    cone=np.c_[i,(i+1)%16,np.full(16,16)]
    assert np.tan(np.deg2rad(34))<1.80/2.32
    extra=np.vstack([j,cone+len(q)])+len(v)
    name,=[row[0] for row in a.parts[BOW]['extras']['source_runs']]
    repack(a,BOW,np.vstack([v,q,seat]),np.vstack([n,h,norms]),
           np.vstack([t,w,uv]),f,~side,(name,extra))
