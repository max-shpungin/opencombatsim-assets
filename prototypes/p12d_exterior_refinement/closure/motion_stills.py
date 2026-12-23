# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Read the actual portable animation for complementary mechanism close-ups."""
from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from moving_mesh import OUT, TARGET, digest

assert json.loads((OUT/"motion_review.json").read_bytes())["sha256"]==digest(TARGET)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=str(TARGET))
scene.render.engine = "CYCLES"
scene.cycles.samples = 8
scene.cycles.max_bounces = 3
scene.cycles.use_denoising = True
scene.render.resolution_x,scene.render.resolution_y = 1280,720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.world = bpy.data.worlds.new("Sky")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (.36,.46,.58,1)
bg.inputs[1].default_value = .94
for direction,energy in [((-4,2,7),3.2),((3,-1,-1),1.5),((-2,-3,-4),1.25)]:
    lamp = bpy.data.lights.new("Sun","SUN")
    lamp.energy,lamp.angle = energy,.32
    light = bpy.data.objects.new("Sun",lamp)
    scene.collection.objects.link(light)
    light.rotation_euler = Vector(direction).to_track_quat("Z","Y").to_euler()
cam = bpy.data.cameras.new("Review")
eye = bpy.data.objects.new("Review",cam)
scene.collection.objects.link(eye)
scene.camera = eye
cam.clip_start = .01
dest = OUT/"motion_stills"
dest.mkdir(exist_ok=True)
shots = [
    ("hook",42,(0,-4.07,.54),(1,-.29,-.18),5.5,74),
    ("starter",6,(-.32,-4.72,1.),(.52,-.68,-1),2.2,64),
    ("hinge",42,(0,-3.31,1.),(1,-.3,-.45),1.3,85),
    ("nose",12.5,(0,3.28,1.),(.88,.69,-.14),6,50),
    ("swing",17.5,(0,-1.91,.76),(.36,.7,-1),6,43),
    ("brakes",32,(0,-1.32,1.),(.48,.8,-1),4,54),
    ("open",2.6,(-.19,1.85,2.28),(-1,.27,.34),5,44),
    ("controls",26.9,(0,-3.54,1.7),(-.36,-.95,.48),11,38),
]
for name,sec,centre,direction,distance,lens in shots:
    scene.frame_set(round(sec*30))
    eye.location = Vector(centre)+Vector(direction).normalized()*distance
    eye.rotation_euler = (Vector(centre)-eye.location).to_track_quat("-Z","Y").to_euler()
    cam.lens = lens
    scene.render.filepath = str(dest/(name+".png"))
    bpy.ops.render.render(write_still=True)
