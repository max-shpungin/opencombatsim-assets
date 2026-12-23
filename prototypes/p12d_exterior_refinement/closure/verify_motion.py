# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Read the review copy back from disk. No production gates or bindings change."""
from pathlib import Path
import sys
import json
import math

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from moving_mesh import unpack,digest,array,OUT,SOURCE,TARGET


def audit():
    doc,data = unpack(TARGET)
    old,raw = unpack(SOURCE)
    for k in ("materials","samplers","textures","images","asset","scene","scenes"):
        assert old[k]==doc[k],k
    for v in doc["images"]:
        def pixels(d,b):
            view = d["bufferViews"][v["bufferView"]]
            p = view["byteOffset"]
            return b[p:p+view["byteLength"]]
        assert pixels(doc,data)==pixels(old,raw)
    assert len(doc["nodes"])==len(old["nodes"])+7
    for src,copy in zip(old["nodes"],doc["nodes"]):
        assert all(src.get(k)==copy.get(k) for k in
                   ("name","extras","mesh","rotation","translation","scale"))
    parts = [p for m in doc["meshes"] for p in m["primitives"]]
    assert sum(doc["accessors"][p["indices"]]["count"] for p in parts)==262682*3
    for p in parts:
        indices = array(doc,data,p["indices"])
        attrs = p["attributes"]
        n = doc["accessors"][attrs["POSITION"]]["count"]
        assert indices.max()<n and indices.size%3==0
        assert all(doc["accessors"][idx]["count"]==n for idx in attrs.values())
    clip, = doc["animations"]
    keys = set()
    for c in clip["channels"]:
        curve = clip["samplers"][c["sampler"]]
        name = doc["nodes"][c["target"]["node"]]["name"]
        path = c["target"]["path"]
        assert (name,path) not in keys
        keys.add((name,path))
        times = array(doc,data,curve["input"]).ravel()
        samples = array(doc,data,curve["output"])
        assert len(times)==len(samples) and times[0]==0 and times[-1]==46
        assert np.isfinite(samples).all() and np.all(np.diff(times)>0)
        assert np.max(np.abs(samples-samples[0]))>1e-4,(name,path)
        if path=="rotation":
            assert np.max(abs(np.linalg.norm(samples,axis=1)-1))<2e-6
            assert np.min((samples[1:]*samples[:-1]).sum(axis=1))>.99,name
        else:
            assert path=="translation"
    return {n for n,k in keys},len(keys)


targets,channels = audit()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=str(TARGET),merge_vertices=False)
obj = scene.objects
assert len(obj)==234
assert all("Station_"+str(i) in obj for i in range(1,8)) and "PilotSocket_0" in obj
assert not any(n.name.startswith("Gauge_") for n in obj)
assert len([i for i in bpy.data.images if i.packed_file])==14
laws = {o.name:json.loads(o["ocs_motion"]) for o in obj if "ocs_motion" in o}
driven = {name for name,law in laws.items() if law["group"]!="Stations"}
assert len(driven)==113 and driven<=targets
print("Animation check",len(targets),channels,len(driven))


def state(frame):
    scene.frame_set(int(frame),subframe=frame%1)


def deviation(m,n):
    return max(abs(a-b) for u,v in zip(m,n) for a,b in zip(u,v))


def rfu(values):
    x,y,z = values
    return Vector((x,-z,y))


def local(n):
    return obj[n].matrix_local


def world(n):
    return obj[n].matrix_world


state(0)
rest = {o.name:o.matrix_local.copy() for o in obj}
peak = {n:0 for n in targets}
error = dict(gear_knee=0,gear_foot=0,brake_pin=0,stay_axis=0)
angles = {n:[0.,0.] for n in driven if "travel" in laws[n] and "jack" not in laws[n]}
points = {}
for side in "LR":
    rod = "BrakeRod_"+side
    points[rod] = Vector((0,min(v.co.y for v in obj[rod].data.vertices),0))
for i in range(1381):
    state(i)
    for n in targets:
        peak[n] = max(peak[n],deviation(local(n),rest[n]))
    for n,ends in angles.items():
        axis = rfu(laws[n]["axis"])
        q = (rest[n].inverted()@local(n)).to_quaternion()
        deg = math.degrees(2*math.atan2(q.axis.dot(axis)*math.sin(q.angle/2),q.w))
        ends[:] = min(ends[0],deg),max(ends[1],deg)
    for s in "LR":
        upper,lower,leg = [k+"_"+s for k in ("UpperSideBrace","LowerSideBrace","LandingGear_Main")]
        law = laws[upper]
        a,b,k = (rfu(law[j]) for j in ("upper","lower","knee"))
        top = local(upper)@(k-a)
        bottom = local(lower)@(k-b)
        base = local(leg)@rest[leg].inverted()@b
        rod,plate = "BrakeRod_"+s,"SpeedBrake_"+s
        pin = local(plate)@rfu(laws[rod]["jack"]["pin"])
        stay = local("Stay_"+s)
        delta = local("Piston_"+s).translation-stay.translation
        for key,dist in (("gear_knee",(top-bottom).length),
                         ("gear_foot",(base-local(lower).translation).length),
                         ("brake_pin",(local(rod)@points[rod]-pin).length),
                         ("stay_axis",(stay.to_3x3()@Vector((0,0,delta.length))-delta).length)):
            error[key] = max(error[key],dist)
reset = max(deviation(local(n),rest[n]) for n in rest)
print("Playback",reset,min(peak.values()),error)
assert reset<.00001 and min(peak.values())>.0001 and max(error.values())<.0001
for n,ends in angles.items():
    assert max(abs(a-b) for a,b in zip(sorted(laws[n]["travel"]),ends))<.015,(n,ends,laws[n])
print("Endpoints",len(angles))
state(42*30)
hook = obj["Hook_arm"]
height = min((hook.matrix_world@v.co).z for v in hook.data.vertices)
assert abs(height)<.00001,height
report = dict(file=TARGET.name,sha256=digest(TARGET),base=digest(SOURCE),frames=1381,
              seconds=46,fps=30,nodes=len(obj),channels=channels,animated_nodes=sorted(targets),
              articulated=len(driven),full_joint_ranges_deg=angles,peak_pin_error_m=error,
              deployed_hook_ground_gap_m=height,loop_max_matrix_delta=reset,blender=bpy.app.version_string)
(OUT/"motion_review.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8",newline="\n")
