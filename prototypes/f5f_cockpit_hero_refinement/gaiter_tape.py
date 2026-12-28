# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Separate the MS25451 boot seaming tape from the metal-coloured zip.

The narrow foot flange used 144 texels for less than 4 mm across its
slope. Under a grazing view its mip reached another part of the B8 sheet.
Keep the physical seam, both mesh streams and zipper. Rescale across the
fold only and use the uninterrupted duck fabric beyond the sewn teeth.
"""
import numpy as np


def tape(a, name):
    key=(name+'_Panels','B8_Albedo_PBR')
    v,n,t,f=a.unpack(key)
    xyz=v[f]
    lo,hi=t[f].min(1),t[f].max(1)
    use=(xyz[:,:,1].min(1)>-847.03)&(xyz[:,:,1].max(1)<-843.5)
    use&=(lo[:,0]>1879.99)&(hi[:,0]<2024.01)&(lo[:,1]>1079.99)&(hi[:,1]<1224.01)
    ids=np.unique(f[use])
    assert use.sum()==128 and len(ids)==108 and not np.isin(ids,f[~use]).any()
    assert np.array_equal(np.unique(t[ids,1]),[1080.,1152.,1224.])
    t[ids,1]=1189.+(t[ids,1]-1152.)/24.
    a.put(key,v,n,t,f)


def apply(a,sheet,repack):
    for station in ('Pilot','Instructor'):
        tape(a,station)
