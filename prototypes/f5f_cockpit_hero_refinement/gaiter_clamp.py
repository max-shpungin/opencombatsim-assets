# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors


"""F-2 gaiter clamps. Match both buried lips to the 14-sided rubber cuff.

The original free diameter is 43.90 mm. Preserve the two shoulders,
the complete central web and the original chart. Restore the inward
sectors of the lower edge to their outside winding. The gaiter itself,
zipper, control shaft, stick and fasteners do not move.
"""
from collections import Counter
import numpy as np
from land_stock import groups,zip_sectors
from structure import Form,unit,Z


def raised(body):
    island=groups(body.p,body.f)
    root,=[i for i,n in Counter(island).items() if n==216]
    mask=island==root
    dims=np.unique(body.uv[body.f[mask],1])
    assert np.max(abs(dims-[288.,360.,432.,504.]))<.001
    pre=body.p[body.f[mask]]-[0,295,-724.45]
    sign=np.cross(pre[:,1]-pre[:,0],pre[:,2]-pre[:,0])
    inward=np.sum(pre.mean(1)*sign,axis=1)<0
    assert inward.sum()==11
    body.keep[mask]=False
    # The gasket uses the same phase on all 14 stock meridians.
    # Nest both edges 0.20 mm into that gasket. Use two sectors per
    # meridian on the exposed crown and a hard crease at each shoulder.
    y=body.p[:,1]-295
    radius=np.hypot(body.p[:,0],y)
    seal=(abs(radius-21)<.001)&(abs(body.p[:,2]+726)<.001)
    circle=np.arctan2(y[seal],body.p[seal,0])*14/(2*np.pi)
    assert len(circle)>=14 and np.max(abs(circle-np.round(circle)))<.0001
    def ring(n,r,z):
        a=np.linspace(0.,2*np.pi,n+1)
        d=np.c_[np.cos(a),np.sin(a),a*0]
        d[-1]=d[0]
        return [0.,295.,z]+r*d,d
    rings=[ring(n,r,z) for n,r,z in (
        (14,20.80,-726.50),(28,21.95,-726.1105),
        (28,21.95,-722.7895),(14,20.80,-722.40))]
    for i,slope in enumerate((-1.15/.3895,0.,1.15/.3895)):
        rows=[]
        for j in (i,i+1):
            q,d=rings[j]
            uv=np.c_[np.linspace(1880,2024,len(d)),np.full(len(d),504-72*j)]
            rows.append(np.c_[q,unit(d+slope*Z),uv])
        m,n=[len(q)-1 for q in rows]
        data=np.vstack(rows)
        f=[[j+layer*(m+1) for layer,j in tri] for tri in zip_sectors(m,n)]
        body.piece(data[:,:3],data[:,3:6],data[:,6:],f)
    v=np.vstack(body.pieces)[:,:3]
    patch=np.vstack(body.fresh)-len(body.p)
    p=v[patch]-[0,295,-724.45]
    assert len(p)==140
    assert np.min(np.sum(p.mean(1)*np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1))>0
    print(body.key[0],int(inward.sum()),'lower facets restored, clamp saving',int(mask.sum())-len(p))


def apply(a,sheet,repack):
    for station in ('Pilot','Instructor'):
        body=Form(a,station+'_Panels','B8_Albedo_PBR')
        raised(body)
        body.finish(a,repack)
