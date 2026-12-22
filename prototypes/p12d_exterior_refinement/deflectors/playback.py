# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check the portable aircraft separately from its authoring scene in Blender."""
import bpy
import hashlib
import json
from pathlib import Path
import sys
from math import degrees
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from review_glb import TARGET

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 24
bpy.ops.import_scene.gltf(filepath=str(TARGET))
assert not any(obj.name.startswith("Gauge_") for obj in scene.objects)
assert all("Station_"+str(n) in scene.objects for n in range(1,8))
assert all(n in scene.objects for n in ("Airframe","VerticalFin","Canopy","Stabilator_L",
            "Stabilator_R","WingBox_L","WingBox_R","LandingGear_Nose","EjectionSeat_Front"))
images = [im for im in bpy.data.images if im.source=="FILE"]
assert len(images)>=14 and all(im.size[0] and im.size[1] and im.packed_file for im in images)
def pose(t):
    scene.frame_set(round(t*24))
    return {o.name:o.matrix_world.copy() for o in scene.objects}

base = pose(0)
pts = [base[o.name]@Vector(v) for o in scene.objects if o.type=="MESH" for v in o.bound_box]
extent = [max(v[k] for v in pts)-min(v[k] for v in pts) for k in range(3)]
assert 8<extent[0]<8.6 and 14.6<extent[1]<14.8 and 3.8<extent[2]<4.5,extent
frames = {}
doors = ["GunGasDeflector_"+side for side in "LR"]
for t,want in ((0,0),(1,0),(1.5,39),(2,78),(3,78),(3.5,39),(4,0),(5,0)):
    now = pose(t)
    assert all(now[n]==base[n] for n in base if n not in doors)
    frames[t] = []
    for n in doors:
        assert (now[n].translation-base[n].translation).length<1e-6
        angle = degrees(now[n].to_quaternion().angle)
        assert abs(angle-want)<.002,(t,n,angle)
        frames[t].append(angle)
record = dict(sha256=hashlib.sha256(TARGET.read_bytes()).hexdigest(),file=TARGET.name,
              bytes=TARGET.stat().st_size,blender=bpy.app.version_string,nodes=len(base),
              images=len(images),bounds_m=extent,angle_deg_by_second=frames)
print("Portable review",record)
(TARGET.parent/"playback.json").write_text(json.dumps(record,indent=2))

# Optional local inspection file, opening directly on the whole aircraft.
# The GLB remains the portable source. No camera, lights or extra mesh.
if "--blend" in sys.argv:
    scene.frame_start,scene.frame_end = 0,120
    scene.frame_set(0)
    for frame, label in [(0,"Closed"),(36,"Opening"),(48,"Raised"),(84,"Closing"),(96,"Closed")]:
        scene.timeline_markers.new(label,frame=frame)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    for area in bpy.context.screen.areas:
        if area.type != "VIEW_3D":
            continue
        view = area.spaces.active
        view.overlay.show_overlays = False
        view.shading.type = "MATERIAL"
        view.shading.studiolight_background_alpha = 0.
        view.shading.studiolight_rotate_z = .72
        view.lens = 48
        view.clip_start = .005
        region = view.region_3d
        region.view_perspective = "PERSP"
        region.view_rotation = Vector((1.1,-1.35,-.71)).to_track_quat("-Z","Y")
        region.view_location = Vector((0,.65,1.59))
        region.view_distance = 13.
    bpy.ops.file.pack_all()
    path = TARGET.with_suffix(".blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=True)
    assert len(bpy.context.scene.objects)==len(base)
    assert len([i for i in bpy.data.images if i.packed_file])==14
    assert bpy.context.scene.frame_end==120 and bpy.context.scene.frame_current==0
    print("Reopened packed Blender review",path,path.stat().st_size)
