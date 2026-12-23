# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Set continuous swatch coordinates at common edge points before Interchange."""
from collections import defaultdict
from itertools import combinations
import numpy as np
from inventory import array


def groups(tris):
    # Work on whole indexed UV islands. Moving a single corner can invert
    # a narrow facet on these small, constant-pigment areas of the atlas.
    refs=defaultdict(list)
    for i,row in enumerate(tris):
        for j in row:refs[j].append(i)
    def island(j):
        stack=[j]
        done=set()
        while stack:
            n=stack.pop()
            if n in done:continue
            done.add(n)
            for f in refs[n]:
                stack.extend(tris[f])
        return sorted(done)
    return refs,island


def align(doc,data):
    record={}
    for obj in doc['nodes']:
        name=obj['name']
        if name not in ('EjectionSeat_Front','Light_Bay_L','Light_Bay_R','Fittings'):continue
        item,=[p for p in doc['meshes'][obj['mesh']]['primitives']
               if doc['materials'][p['material']]['name'] in ('Northrop | Improved seat','Equipment')]
        xyz,uv,n,t=[array(doc,data,item['attributes'][k]) for k in
                     ('POSITION','TEXCOORD_0','NORMAL','TANGENT')]
        idx=array(doc,data,item['indices']).reshape(-1,3)
        same=defaultdict(list)
        for i,p in enumerate(xyz):same[tuple(p)].append(i)
        refs,find=groups(idx)
        bit=t[:,:3]/np.linalg.norm(t[:,:3],axis=1)[:,None]
        start=uv.copy()
        moves=[]
        seen=set()
        for row in same.values():
            for j,k in combinations(row,2):
                if t[j,3]!=t[k,3] or not np.array_equal(n[j],n[k]):continue
                if min(refs[j])>min(refs[k]):j,k=k,j
                delta=uv[j]-uv[k]
                if not 1.e-7<abs(delta).max()<=2./2048:continue
                tangent_gap=np.linalg.norm(bit[j]-bit[k])
                # Tangent-aligned strips share a continuous edge. A small
                # rolled fitting with a distinct projection needs a gutter.
                shared=tangent_gap<1.e-5
                if not shared and (name!='Fittings' or tangent_gap>.0245):continue
                band=find(k)
                if j in band or k in seen:continue
                if not shared:
                    axis=abs(delta).argmax()
                    delta[axis]-=np.sign(delta[axis])*2.55/2048
                    delta[1-axis]=0
                assert len(band)<=12 and abs(delta).max()<2.6/2048
                uv[band]+=delta
                seen.update(band)
                moves.append(dict(points=len(band),shift_px=(delta*2048).tolist(),continuous=bool(shared)))
        def edges(src):
            q=src[idx].astype(float)
            return q[:,1:]-q[:,:1]
        a,b=edges(start),edges(uv)
        assert abs(a-b).max()<2.e-7 and np.all(np.linalg.det(a)*np.linalg.det(b)>0.)
        record[name]=moves
    return record
