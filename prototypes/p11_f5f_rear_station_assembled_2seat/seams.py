"""Detect positive-area coplanar contacts on the closed canopy, bows and sill lands.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
import numpy as np

SEAM_PARTS = ('TandemCanopy_Clamshell','WindscreenBow_Front','Intercockpit_Bulkhead',
              'Intercockpit_Windblast_Screen','Weatherstrip','HingePins',
              'CockpitTub_Front','CockpitTub_Rear')


def check_seams(triangles):
    # Work in mm. Disregard contacts along a single vertex or shared edge.
    names, arrays = [],[]
    for name in SEAM_PARTS:
        t = np.array(triangles[name],dtype=float)*1000
        if name.startswith('CockpitTub'):
            # Retain the upper sidewalls and every face reaching a sill land.
            t = t[(abs(t[:,:,0]).max(axis=1)>410) &
                  (t[:,:,2].max(axis=1)>(-237 if name.endswith('Front') else -107))]
        arrays.append(t)
        names.extend([name]*len(t))
    tri = np.concatenate(arrays)
    normal = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    norm = np.linalg.norm(normal,axis=1)
    normal /= np.maximum(norm[:,None],1e-15)
    lo,hi = tri.min(axis=1),tri.max(axis=1)
    order = np.argsort(lo[:,1])
    starts = lo[order,1]
    counts = Counter()
    samples = {}
    for k,i in enumerate(order):
        if norm[i]<1e-6:
            continue
        end = np.searchsorted(starts,hi[i,1]+.0005,'right')
        js = order[k+1:end]
        js = js[((hi[js]+.0005>=lo[i]) & (lo[js]<=hi[i]+.0005)).all(axis=1)]
        if not len(js):
            continue
        js = js[(norm[js]>1e-6) & (np.abs(normal[js]@normal[i])>1-1e-8)]
        js = js[(np.abs((tri[js]-tri[i,0])@normal[i])<.0005).all(axis=1)]
        for j in js:
            # Both triangles contribute their three in-plane separating axes.
            edges = tri[[i,j]]-tri[[i,j]][:,[1,2,0]]
            axes = np.cross(edges.reshape(6,3),normal[i])
            axes /= np.linalg.norm(axes,axis=1,keepdims=True)
            a,b = tri[[i,j]]@axes.T
            depth = np.minimum(a.max(axis=0),b.max(axis=0))-np.maximum(a.min(axis=0),b.min(axis=0))
            if depth.min()>.001:
                pair = ' / '.join(sorted((names[i],names[j])))
                counts[pair] += 1
                samples.setdefault(pair,np.round(tri[i].mean(axis=0),2).tolist())
    print('Coplanar triangles',len(tri),dict(counts),samples,flush=True)
    return dict(triangles=len(tri),overlaps=dict(counts),first_mm=samples)
