"""Locate potentially visible coincident surfaces on the complete delivered GLB.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
import hashlib
import json
from math import atan, cos, radians, tan
from pathlib import Path
import sys
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from verify_eyes import DATUM, IPDS, X, scene
from views import VIEWS


def parallel(tri, reverse=False):
    """Find overlaps, including an optional second pass for opposing normals.

    Millimetres. Quantised plane buckets are only a broad-phase heuristic.
    This complements the exact canopy contact tests. Opposing faces can both render on
    double-sided parts. A boundary shared only along an edge is allowed.
    """
    n = np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1.e-12)
    centre = tri.mean(1)
    key = np.rint(np.column_stack([n*2000, (centre*n).sum(1)*30])).astype("i4")
    if reverse:
        major = np.argmax(abs(n),axis=1)
        key *= np.where(n[np.arange(len(n)),major] < 0,-1,1)[:,None]
    order = np.lexsort(key.T)
    k = key[order]
    starts = np.r_[0, np.flatnonzero((k[:-1]!=k[1:]).any(1))+1, len(order)]
    lo, hi = tri.min(1), tri.max(1)
    tol = .0015
    def intervals(a, b):
        # Reject disjoint triangles and edge-only contact on the in-plane
        # separating axes from each face. Return minimum overlap in mm.
        f = tri[a]
        axes = np.cross(n[a,None], np.roll(f,-1,axis=1)-f)
        axes /= np.maximum(np.linalg.norm(axes,axis=2,keepdims=True), 1.e-12)
        x, y = axes @ f.transpose(0,2,1), axes @ tri[b].transpose(0,2,1)
        return (np.minimum(x.max(2), y.max(2))-np.maximum(x.min(2), y.min(2))).min(1)
    def near(a, b):
        return np.max(np.abs(((tri[b]-centre[a,None])*n[a,None]).sum(2)), axis=1)<tol
    def candidates(groups):
        # Send small equal-plane groups through one vectorised pass.
        for count in np.unique(groups):
            first = starts[:-1][groups==count]
            if count<2:
                continue
            if count<=80:
                u, v = np.triu_indices(count, 1)
                yield (order[(first[:,None]+index).ravel()] for index in (u,v))
            else:
                for start in first:
                    h = order[start:start+count]
                    for z in range(0,count,150):
                        f = h[z:z+150]
                        u,v = np.where((f[:,None]<h) & (hi[f,None]>=lo[h]-tol).all(2)
                                       & (lo[f,None]<=hi[h]+tol).all(2))
                        yield f[u], h[v]
    for i, j in candidates(np.diff(starts)):
        ok = (hi[i]>=lo[j]-tol).all(1) & (lo[i]<=hi[j]+tol).all(1)
        i, j = i[ok], j[ok]
        if not len(i):
            continue
        ok = near(i,j) & near(j,i)
        if reverse:
            ok &= (n[i]*n[j]).sum(1)<0
        i, j = i[ok], j[ok]
        depth = np.minimum(intervals(i,j),intervals(j,i))
        for k in np.flatnonzero(depth>.003):
            yield int(i[k]), int(j[k]), float(depth[k]), n[i[k]]


def both_orders(tri):
    for i,j,w,n in parallel(tri):
        yield i,j,w,n,False
    for i,j,w,n in parallel(tri,reverse=True):
        yield i,j,w,n,True


def sample(x, y, normal):
    # Intersect the faces before testing the overlap from each observer.
    points = x
    for a,b in zip(y,np.roll(y,-1,axis=0)):
        distance = (points-a) @ np.cross(normal,b-a)
        clipped = []
        for k,p in enumerate(points):
            u,v = distance[k-1],distance[k]
            if (u>=0)!=(v>=0):
                clipped.append(points[k-1]+(p-points[k-1])*u/(u-v))
            if v>=0:
                clipped.append(p)
        points = np.array(clipped)
    assert len(points)
    return Vector(points.mean(0))


def observers():
    # Both eyes at all three IPDs, plus the circumscribed cone of each
    # inspection view. Cones deliberately include some off-screen points.
    for station, centre in enumerate(DATUM):
        for ipd in IPDS:
            for side in (-1,1):
                yield f"eye_{station}_{side*ipd/2:g}", centre+X*(side*ipd/2), None, -1
    for key, (_,eye,aim,fov) in VIEWS.items():
        origin = Vector(eye)
        aperture = atan(tan(radians(fov/2))*np.hypot(1,1.5))
        yield key,origin,(Vector(aim)-origin).normalized(),cos(aperture)


def sightlines(raw, tri, owners, solid, opaque):
    """Find occluded controls at rest. A visible face does not imply legibility."""
    doc = json.loads(raw[20:20+int.from_bytes(raw[12:16], "little")])
    index = {}
    for i,name in enumerate(owners):
        index.setdefault(name,[]).append(i)

    def surfaces(node):
        if node['name'] in index:
            yield from index[node['name']]
        else:
            # The pitch joint of a two-axis gimbal carries the roll part.
            for child in node.get('children',[]):
                yield from surfaces(doc['nodes'][child])

    result = {}
    for node in doc['nodes']:
        tags = node.get('extras',{})
        if 'ocs_control_id' not in tags:
            continue
        indices = list(surfaces(node))
        assert indices, node['name']
        allowed = {owners[i] for i in indices}
        t = tri[indices]
        area = np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)
        probes = [Vector(c) for c in t.mean(1)[area.argsort()[::-1]]]
        centre = DATUM[tags['ocs_seat_id']]
        result[tags['ocs_control_id']] = row = {}
        for x,y,z in ([(0,0,0)]+[(s*d/2,0,0) for d in IPDS for s in (-1,1)] +
                      [(-135,100,10),(135,100,10),(0,135,110),(0,125,-110),
                       (-120,30,-90),(120,30,-90)]):
            origin = centre + Vector((x,y,z))
            blockers = Counter()
            for point in probes:
                ray = point-origin
                _,_,hit,_ = solid.ray_cast(origin,ray,ray.length-.01)
                if hit is None or opaque[hit] in allowed:
                    break
                blockers[opaque[hit]] += 1
            else:
                row[f"{x:g},{y:g},{z:g}"] = blockers.most_common(2)
    return result


def inspect(path):
    raw = path.read_bytes()
    _,solid,opaque,_,tri,owners,*_ = scene(raw)
    views = list(observers())
    result = dict(sha256=hashlib.sha256(raw).hexdigest(), observers=len(views),
                  triangles=len(tri), candidates=0, exposed=[],
                  occlusion=sightlines(raw,tri,owners,solid,opaque))
    result["opposed_candidates"] = 0
    for i,j,width,normal,reverse in both_orders(tri):
        result["opposed_candidates" if reverse else "candidates"] += 1
        point = sample(tri[i],tri[j,::-1] if reverse else tri[j],normal)
        visible = []
        for name,origin,axis,limit in views:
            ray = point-origin
            if axis is not None and ray.dot(axis)<limit*ray.length:
                continue
            if ray.length>.01 and solid.ray_cast(origin,ray,ray.length-.01)[2] is None:
                visible.append(name)
        if visible:
            result["exposed"].append(dict(triangles=[i,j], opposing=reverse, owners=[owners[i],owners[j]],
                point_mm=[round(c,4) for c in point], width_mm=round(width,4), seen_by=visible))
    result["exposed"].sort(key=lambda r: -r["width_mm"])
    return result


if __name__=="__main__":
    folder = HERE
    if "--" in sys.argv:
        name, = sys.argv[sys.argv.index("--")+1:]
        assert 7<=len(name)<=40 and set(name)<=set("0123456789abcdef")
        folder = HERE/"_renders"/"archive"/name
    data = inspect(folder/"f5f_2seat.glb")
    out = "contacts.json" if folder==HERE else "contacts_"+folder.name+".json"
    (HERE/"_renders"/out).write_text(json.dumps(data,indent=2)+"\n","utf8")
    print("Controls",len(data["occlusion"]),"hidden at both 64 mm design eyes",
          [k for k,blocked in data["occlusion"].items() if {"-32,0,0","32,0,0"} <= blocked.keys()])
    print("Coplanar candidates",data["candidates"],"potentially visible",len(data["exposed"]))
    print("Opposing candidates",data["opposed_candidates"])
    print(Counter(" / ".join(row["owners"]) for row in data["exposed"]))
    if folder==HERE:
        assert not data["exposed"],data["exposed"][:4]
