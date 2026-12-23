# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check the exported pivot against its fixed bearings and the closed metal islands."""
from pathlib import Path
import hashlib
import json
import sys
from math import radians

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = Path(__file__).resolve().parent/"_renders"
if "--closure" in sys.argv:
    OUT = OUT.parents[1]/"closure"/"_renders"
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from brace import solve

MODEL = OUT/"F5E.glb"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(MODEL),merge_vertices=False)
objects = bpy.context.scene.objects


def islands(obj):
    # Group position-equivalent vertices split by material, normal or UV.
    verts = [p.co.copy() for p in obj.data.vertices]
    key = [tuple(round(x,6) for x in v) for v in verts]
    parents = dict(zip(key,key))
    def root(i):
        while parents[i]!=i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    # A stencil card is an open offset surface by design. Check all of
    # the metal underneath, including its cap, lip and inset web.
    faces = [f.vertices[:] for f in obj.data.loop_triangles
             if obj.data.materials[f.material_index].name != "Transfers"]
    for i,j,k in faces:
        parents[root(key[i])] = root(key[j])
        parents[root(key[k])] = root(key[j])
    groups = {}
    for tri in faces:
        groups.setdefault(root(key[tri[0]]),[]).append(tri)
    return verts,key,sorted(groups.values(),key=len,reverse=True)


def connected(name):
    obj = objects[name]
    vertices,key,groups = islands(obj)
    roots = list(range(len(groups)))
    def root(i):
        while i!=roots[i]:
            i = roots[i]
        return i
    trees = []
    for i,g in enumerate(groups):
        edges = [(key[a],key[b]) for u,v,w in g for a,b in ((u,v),(v,w),(w,u))]
        unique = set(edges)
        if name.startswith(("BrakeBearing","SpeedBrake","LeadingEdgeFlap","TrailingEdgeFlap","Aileron")):
            assert len(edges)==len(unique) and all((b,a) in unique for a,b in edges),(name,i)
        tree = BVHTree.FromPolygons(vertices,g,all_triangles=True)
        for other,t in enumerate(trees):
            if tree.overlap(t):
                roots[root(i)] = root(other)
        trees.append(tree)
    disconnected = [g for i,g in enumerate(groups) if root(i)!=root(0)]
    assert not disconnected,(name,len(disconnected))
    return len(groups)



def sweep():
    source = hashlib.sha256(MODEL.read_bytes()).hexdigest()
    records = dict(sha256=source,poses={},gear_samples=201,brake_samples=181)
    records["groups"] = {name:connected(name) for name in sorted(objects.keys()) if
        objects[name].type == "MESH" and (name.startswith(("BrakeBearing_", "SpeedBrake_", "Station_", "MainDoor_Strut_",
                         "TrunnionDoor_", "UpperSideBrace_", "LowerSideBrace_", "SideBraceMount_",
                         "LandingGear_Main_", "LeadingEdgeFlap_", "TrailingEdgeFlap_", "Aileron_"))
        or name == "Canopy")}
    problems = {}
    def tree(name,matrix=None):
        obj = objects[name]
        mat = obj.matrix_world if matrix is None else matrix
        return BVHTree.FromPolygons([mat@v.co for v in obj.data.vertices],
                                    [t.vertices[:] for t in obj.data.loop_triangles],all_triangles=True)
    def hit(a,b,u,label):
        overlap = a.overlap(b)
        if overlap:
            problems.setdefault(label,[]).append(u)
    def encode(m):
        x,y,z = m.translation
        w,a,b,c = m.to_quaternion()
        return dict(local=[100*x,-100*y,100*z,-a,b,-c,w],
                    world=[[100*j,100*i,100*k] for i,j,k in
                           (m@Vector(v) for v in ((0,0,0),(1,0,0),(0,-1,0)))])
    for side,suffix in ((-1,"_L"),(1,"_R")):
        leg = "LandingGear_Main"+suffix
        fixed = "SideBraceMount"+suffix
        upper,lower = "UpperSideBrace"+suffix,"LowerSideBrace"+suffix
        law = json.loads(objects[upper]["ocs_motion"])
        stationary = {n:tree(n) for n in objects.keys() if n.startswith(
            ("MainWell"+suffix,"TrunnionCuff"+suffix,"Station_Inbd"+suffix,"WingBox"+suffix,
             "Airframe","FixedCuff","MainBearing"+suffix,"InboardBearing"+suffix,
             "CuffBearing"+suffix,"Gauge_"))}
        for n,stop in ((leg,side*107),("MainDoor_Strut"+suffix,side*107),
                      ("MainDoor_Inboard"+suffix,-side*78),("TrunnionDoor"+suffix,side*112),
                      ("SpeedBrake"+suffix,45)):
            assert json.loads(objects[n]["ocs_motion"])["travel"]==[0,stop],n
        def rotation(n,angle):
            return objects[n].matrix_world@Matrix.Rotation(radians(angle),4,'Y')
        for step in range(201):
            u = step/200
            fraction = min(1,max(0,(u-.15)/.7))
            late = max(0,(u-.85)/.15)
            gear = rotation(leg,side*107*fraction)
            pose = solve(side,gear,objects[leg].matrix_world,law)
            moving = {n:tree(n,rotation(n,side*ang)) for n,ang in (
                ("MainDoor_Strut"+suffix,107*fraction),("MainDoor_Inboard"+suffix,-78*late),
                ("TrunnionDoor"+suffix,112*late))}
            aa,bb = tree(upper,pose[upper]),tree(lower,pose[lower])
            mount,wheel = tree(fixed),tree(leg,gear)
            for n,bvh in (stationary|moving).items():
                hit(aa,bvh,u,upper+"/"+n)
                hit(bb,bvh,u,lower+"/"+n)
                if n in moving:
                    hit(mount,bvh,u,fixed+"/"+n)
            hit(aa,wheel,u,upper+"/"+leg)
            hit(aa,mount,u,upper+"/"+fixed)
            hit(bb,mount,u,lower+"/"+fixed)
            hit(mount,wheel,u,fixed+"/"+leg)
            hit(aa,bb,u,upper+"/"+lower)
            if step in (0,100,185,200):
                key = {0:"parked",100:"mid",185:"doors",200:"stowed"}[step]
                records["poses"].setdefault(key,{}).update({n:encode(m) for n,m in pose.items()})
        bearing = tree("BrakeBearing"+suffix)
        leaf = "SpeedBrake"+suffix
        for step in range(181):
            m = objects[leaf].matrix_world@Matrix.Rotation(radians(step*.25),4,'X')
            hit(tree(leaf,m),bearing,step*.25,leaf+"/bearing")
    for n,t in problems.items():
        print("Failure",n,min(t),max(t),len(t))
    assert not problems
    (OUT/"braces.json").write_text(json.dumps(records,indent=2)+"\n")
    print("Check linkage and brake bearings",source)


sweep()
