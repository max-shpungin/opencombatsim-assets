# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Offline review of the exported bytes, with no source cage or reference in the scene."""
from pathlib import Path
import hashlib
from math import cos, sin, radians
import sys
import bpy
from mathutils import Vector as V

HERE = Path(__file__).resolve().parent
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
draft = '--draft' in args
clay = '--clay' in args
out = HERE / ('_renders' if draft else 'evidence')
out.mkdir(exist_ok=True)
master = (out if draft else HERE) / 'b8_grip.glb'
print('Master',hashlib.sha256(master.read_bytes()).hexdigest(),flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(master))
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
for api in ('OPTIX','CUDA'):
    try:
        prefs.compute_device_type = api
        prefs.refresh_devices()
        if any(d.type==api for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type==api
            scene.cycles.device = 'GPU'
            break
    except TypeError:
        pass
scene.cycles.samples = 8 if draft else 48
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.film_transparent = False
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
world = bpy.data.worlds.new('Softbox')
scene.world = world
if not world.node_tree:
    world.use_nodes = True
nodes, links = world.node_tree.nodes, world.node_tree.links
bg = next(n for n in nodes if n.type=='BACKGROUND')
bg.inputs['Color'].default_value = (.87,.91,.98,1)
path = nodes.new('ShaderNodeLightPath')
mix = nodes.new('ShaderNodeMapRange')
mix.inputs['To Min'].default_value = .31
mix.inputs['To Max'].default_value = 1.45
links.new(path.outputs['Is Camera Ray'],mix.inputs['Value'])
links.new(mix.outputs[0],bg.inputs['Strength'])
if clay:
    mat = bpy.data.materials.new('Shape')
    mat.diffuse_color = (.12,.13,.14,1)
    mat.roughness = .42
    for ob in scene.objects:
        if ob.type=='MESH':
            ob.data.materials[0] = mat

def aim(o, target):
    o.rotation_euler = (V(target)-o.location).to_track_quat('-Z','Y').to_euler()

bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
cam.data.sensor_fit = 'VERTICAL'
cam.data.sensor_height = 36
cam.data.clip_start = .01
lights=[]
for width,height,power,color in [(.17,.32,2.25,(1,.94,.85)),(.095,.42,1.45,(.76,.86,1)),
                                 (.105,.35,2.5,(.9,.94,1)),(.25,.2,1.1,(1,.97,.92))]:
    bpy.ops.object.light_add(type='AREA')
    ob = bpy.context.object
    ob.data.shape = 'RECTANGLE'
    ob.data.size, ob.data.size_y = width,height
    ob.data.energy, ob.data.color = power,color
    lights.append(ob)

# Azimuth from pilot looking forward, elevation, frame height at target and centre (mm).
views = {
    'pilot': (0,61.606980578617005,0,(0,0,0)),
    'shoulder': (41.5,12,112,(0,17,130)),
    'control': (-112,10,194,(0,18,85)),
    'thumb': (-39,17,206,(-10,12,87)),
    'palm': (39,19,196,(5,11,84)),
    'trigger': (-143,28,195,(0,11,83)),
    'worn_angle': (-32,33,204,(-9,15,86)),
    'pair_left': (-46,31,204,(-9,15,86)),
    'pair_right': (132,20,195,(3,14,83)),
    'left': (-90,2,193,(0,15,86)),
    'right': (90,2,193,(0,15,86)),
    'switches': (-39,41,105,(-6,20,119)),
    'fingers': (180,4,190,(0,6,85)),
    'rocker': (-42,16,86,(-24,10,88)),
    'blade': (143,10,113,(0,29,122)),
}
selected = [k for k in args if k in views] or list(views)
for key in selected:
    az,el,height,center = views[key]
    a,e = radians(az),radians(el)
    front,right,up = V((sin(a),-cos(a),0)),V((cos(a),sin(a),0)),V((0,0,1))
    center = V(center)*.001
    dist = .64 if key in ('left','right') else .53
    cam.location = center + dist*(front*cos(e)+up*sin(e))
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.lens = cam.data.sensor_height * dist / (max(1,height)*.001)
    cam.data.shift_x = cam.data.shift_y = 0
    aim(cam,center)
    for ob,(x,y,z) in zip(lights,[(-.255,.18,.31),(.31,.2,.065),(.11,-.295,.235),(-.28,-.14,.02)]):
        ob.location = V((0,.01,.09)) + x*right+y*front+z*up
        aim(ob,(0,.01,.09))
    close = key in ('switches','blade','rocker')
    scene.render.resolution_x = (600 if close else 400) if draft else (1380 if close else 900)
    scene.render.resolution_y = (600 if close else 640) if draft else (1380 if close else 1440)
    if key in ('thumb','worn_angle','pair_left'):
        # Center the switch group and leave room to compare the two shoulders.
        scene.render.resolution_x = 512 if draft else 1152
    if key in ('pilot','shoulder'):
        scene.render.resolution_x,scene.render.resolution_y = 800,704
        cam.data.sensor_fit = 'HORIZONTAL'
        cam.data.sensor_width = 36
        if key=='pilot':
            # Crop the same 36 degree pilot frame as UE around the switch group.
            from math import tan
            cam.location = V((0,-.265,.607))
            aim(cam,cam.location-front*cos(e)-up*sin(e))
            cam.data.lens = 36*720/tan(radians(18))/328
            cam.data.shift_x = (696-720)/328
            cam.data.shift_y = (540-411)/328
    scene.render.filepath = str(out/(('clay_' if clay else '')+key+'.png'))
    bpy.ops.render.render(write_still=True)
