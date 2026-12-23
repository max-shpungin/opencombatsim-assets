# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local convex bores on open sheets, retaining the interpolated UVs."""
import bmesh
import math
from mathutils import Vector


def bores(obj,items):
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    for center,axis,start,stop,radius,segments in items:
        u=axis.orthogonal().normalized()
        v=axis.cross(u)
        boundaries=[(center+axis*start,-axis),(center+axis*stop,axis)]
        for k in range(segments):
            q=math.tau*k/segments
            n=u*math.cos(q)+v*math.sin(q)
            boundaries.append((center+n*radius,n))
        origin=center+axis*((start+stop)/2)
        limit=(stop-start)/2+2*radius
        def eligible(f):
            return all(min(p.co[j] for p in f.verts)<origin[j]+limit and
                       max(p.co[j] for p in f.verts)>origin[j]-limit for j in range(3))
        # Work only on a shortlist. Bisect propagates edge splits into
        # adjacent faces independently of their material or UV island.
        candidates={f for f in bm.faces if eligible(f)}
        for q,n in boundaries:
            cut=set()
            for f in list(candidates):
                if not f.is_valid: continue
                heights=[(p.co-q).dot(n) for p in f.verts]
                if min(heights)<-1e-6 and max(heights)>1e-6:
                    cut.add(f)
                    cut.update(f.verts)
                    cut.update(f.edges)
            if cut:
                result=bmesh.ops.bisect_plane(bm,geom=list(cut),dist=2e-7,plane_co=q,plane_no=n)
                candidates.update(f for f in result['geom'] if isinstance(f,bmesh.types.BMFace))
        def inside(f):
            c=f.calc_center_median()
            return all((c-q).dot(n)<1e-7 for q,n in boundaries)
        drop=[f for f in candidates if f.is_valid and inside(f)]
        assert drop,(obj.name,center,radius)
        bmesh.ops.delete(bm,geom=drop,context='FACES')
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
