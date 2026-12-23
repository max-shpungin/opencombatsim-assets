# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reimport the full GLB. Run the unchanged P-12c checks and the new paired motion."""
import importlib.util
import json
from pathlib import Path
import sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if "--whole" in sys.argv:
    HERE = HERE.parent/"whole_aircraft"
elif "--canopy" in sys.argv:
    HERE = HERE.parent/"canopy"
elif "--underside" in sys.argv:
    HERE = HERE.parent/"underside"
elif "--closure" in sys.argv:
    HERE = HERE.parent/"closure"
OUT = HERE / "_renders"
BASE = HERE.parents[1]/"p12c_f5e_hero_exterior"
spec = importlib.util.spec_from_file_location("sweep",BASE/"sweep.py")
run = importlib.util.module_from_spec(spec)
run.__file__ = str(HERE/"sweep.py")
spec.loader.exec_module(run)

doors = run.group("GunGasDeflectors")
assert doors == ["GunGasDeflector_L","GunGasDeflector_R"]
rec = dict(sha256=run.report["sha256"], samples_per_leaf=201, visual_states={}, checks={})
points, faces = run.geom["Fittings"]


def check_attachments(name):
    """Connected islands of the reimported leaf must touch one another."""
    verts, tris = run.geom[name]
    # glTF splits positions at normals, UV seams and material changes.
    parent = {}
    def root(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v
    key = [tuple(round(float(c),6) for c in v) for v in verts]
    for tri in tris:
        for i in tri:
            parent.setdefault(key[i],key[i])
            parent[root(key[i])] = root(key[tri[0]])
    groups = {}
    for tri in tris:
        groups.setdefault(root(key[tri[0]]),[]).append(tri)
    # Skin, backing plate, hinge strip and two integral pierced ribs.
    assert len(groups)==5,(name,len(groups))
    trees = [BVHTree.FromPolygons(verts,g,all_triangles=True) for g in groups.values()]
    for group,tree in zip(groups.values(),trees):
        corners = [set(key[i] for i in tri) for tri in group]
        assert all(corners[a]&corners[b] for a,b in tree.overlap(tree)),(name,"folded surface")
        edges = [(key[i],key[j]) for a,b,c in group for i,j in ((a,b),(b,c),(c,a))]
        unique = set(edges)
        assert len(unique)==len(edges) and all((b,a) in unique for a,b in edges),(name,"open seam")
    seen = {0}
    stack = [0]
    while stack:
        tree = trees[stack.pop()]
        for i,t in enumerate(trees):
            if i not in seen and tree.overlap(t):
                seen.add(i)
                stack.append(i)
    assert len(seen)==len(trees),(name,"detached",seen)
    return len(seen)


for name,sign in zip(doors,(-1,1)):
    # Separate fixed barrel geometry from the intentionally touching hinge pins.
    barrels = [f for f in faces if all(2.49 < 7.3405-points[k].y < 2.86 and
               .24 < sign*points[k].x < .285 and points[k].z>1.48 for k in f)]
    assert barrels
    barrel = BVHTree.FromPolygons(points,barrels,all_triangles=True)
    law = run.laws[name]
    assert run.objs[name]["ocs_part"]==name
    assert law["travel"][0]==0 and law["travel"][1]>0
    pivot = run.rest[name].translation
    probe = max(run.geom[name][0],key=lambda p:p.length)
    gap = float("inf")
    drift = 0.
    heights = []
    for i in range(201):
        t = min(i,200-i)/100
        pose = {name:run.rotate(name,law["travel"][1]*t)}
        mat = run.world(name,pose)
        moving = run.tree(name,pose)
        assert not moving.overlap(barrel),(name,"barrel",i)
        for key in ("Airframe","Markings","NoseWell","LandingGear_Nose"):
            assert not moving.overlap(run.base[key]),(key,name,i)
        drift = max(drift,(mat.translation-pivot).length)
        heights.append((mat@probe).z)
        gap = min(gap,barrel.find_nearest(mat@probe)[3])
        if i in (0,50,100,200):
            label = {0:"closed",50:"half",100:"raised",200:"reset"}[i]
            q,x,y,z = mat.to_quaternion()
            state = rec["visual_states"].setdefault(label,{})
            state[name] = dict(relative_ue_quat=[-x,y,-z,q], fraction=t,
                axes_cm=[[100*b,100*a,100*c] for a,b,c in
                         (mat@Vector(v) for v in ((0,0,0),(1,0,0),(0,1,0)))])
    assert drift<1e-6 and heights==heights[::-1] and max(heights)-heights[0]>.02
    rec["checks"][name] = dict(connected_islands=check_attachments(name),
        pivot_drift_m=drift,barrel_triangles=len(barrels),
        witness_lift_m=max(heights)-heights[0],min_witness_to_barrel_m=gap)
print("Door sweep",rec["checks"])
(OUT/"doors.json").write_text(json.dumps(rec,indent=2))
