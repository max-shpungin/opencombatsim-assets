"""Scratch-only, shared Blender scene for two independent runtime captures.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
import struct
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
OUT = HERE / "_renders"
sys.path.insert(0, str(HERE))
from generate_fighter_proxy_lods import ASSET_COPYRIGHT, paint, loft, merge
from ocs_mil_std.pbr_bake import write_rgb8_png

bpy.ops.wm.read_factory_settings(use_empty=True)
data = json.loads((OUT / "patch.json").read_text(encoding="utf8"))
h = np.array(data["grid"])
step = data["pitch"]
r = data["runway"]
mid = len(h)//2
half = r["length_m"] / 2
width = r["width_m"] / 2
start = h[mid, mid]
grid = (np.arange(len(h))-mid)*step
track = h[:,mid].copy()-start
# Grade transversely along the sampled centreline. A flat 50 m central pad
# makes all three wheel contacts observable independently of DEM slope.
track[abs(grid)<=step] = 0
h -= start
weight = np.clip((100-abs(grid))/75,0,1)[None,:]*np.clip((half+100-abs(grid))/100,0,1)[:,None]
h += (track[:,None]-.15-h)*weight


def model(name, vertices, faces, materials, slots):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for mat in materials:
        mesh.materials.append(mat)
    for f, slot in zip(mesh.polygons,slots,strict=True):
        f.material_index = slot
    obj = bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    return obj


colors = [(.044,.103,.084),(.071,.153,.097),(.108,.20,.111),(.18,.25,.113),
          (.252,.3,.128),(.33,.34,.158),(.38,.37,.204),(.31,.34,.201)]
mats = [paint(f"Contour{i}",col,.92,.01) for i,col in enumerate(colors)]
verts = [(x,y,h[i,j]) for i,y in enumerate(grid) for j,x in enumerate(grid)]
faces,ids = [],[]
for i,y in enumerate(grid[:-1]):
    for j,x in enumerate(grid[:-1]):
        a = i*len(h)+j
        faces.append((a,a+1,a+len(h)+1,a+len(h)))
        ids.append(7 if abs(x+step/2)<70 and abs(y+step/2)<half+70
                   else min(6,max(0,int((h[i,j]+68)//17))))
model("Heightfield",verts,faces,mats,ids)

verts,faces,ids = [],[],[]
def strip(x1,x2,y1,y2,slot):
    cuts = [y1,*grid[(grid>y1)&(grid<y2)],y2]
    for a,b in zip(cuts,cuts[1:]):
        k = len(verts)
        for x,y in [(x1,a),(x2,a),(x2,b),(x1,b)]:
            verts.append((x,y,np.interp(y,grid,track)+(.042 if slot==1 else 0)))
        faces.append((k,k+1,k+2,k+3))
        ids.append(slot)


strip(-width,width,-half,-15,0)
strip(-width,width,15,half,0)
for sign in [-1,1]:
    edge = sign*(width-1.1)
    strip(edge-.35,edge+.35,-half,half,1)
    for j in range(6):
        x = sign*(2.5+3.35*j)
        for y in [-half+28,half-28]:
            strip(x-.96,x+.96,y-18,y+18,1)
    for y in [-half+260,half-260]:
        strip(10*sign-2.7,10*sign+2.7,y-23,y+23,1)
for y in range(-870,871,60):
    strip(-.29,.29,y-15,y+15,1)
def pad_shadow():
    # Static shadow for this single pose only. Sample the actual exported triangles
    # from the pavement towards the key light, independent of engine shadow settings.
    glb = (HERE/"fighter_proxy_lod0.glb").read_bytes()
    end = 20+struct.unpack_from("<I",glb,12)[0]
    doc = json.loads(glb[20:end])
    def read(index):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        dtype = {5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}[a["componentType"]]
        offset = end+8+v.get("byteOffset",0)+a.get("byteOffset",0)
        return np.frombuffer(glb,dtype,a["count"]*(3 if a["type"]=="VEC3" else 1),offset)
    points,tri = [],[]
    for node in doc["nodes"]:
        for p in doc["meshes"][node["mesh"]]["primitives"]:
            tri.extend((read(p["indices"]).astype(int).reshape(-1,3)+len(points)).tolist())
            points.extend((read(p["attributes"]["POSITION"]).reshape(-1,3)+node.get("translation",[0]*3)).tolist())
    tree = BVHTree.FromPolygons(points,tri,all_triangles=True)
    x = np.linspace(-width,width,1536,endpoint=False)+width/1536
    y = np.linspace(-15,15,1024,endpoint=False)+15/1024
    mask = np.zeros((len(y),len(x)))
    for row in np.where(abs(y)<10)[0]:
        for col in np.where(abs(x)<7)[0]:
            if tree.ray_cast((x[col],.0001,y[row]),(.46,.84,.32))[0] is not None:
                mask[row,col]=1
    for _ in range(6):
        mask = .2*(mask+np.roll(mask,1,0)+np.roll(mask,-1,0)+np.roll(mask,1,1)+np.roll(mask,-1,1))
    rgb = (1-.42*mask)[:,:,None]*np.array([85,92,102])
    path = write_rgb8_png(OUT/"Pavement.png",rgb)
    mat = paint("Pad",(1,1,1),.84,0)
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(path))
    mat.node_tree.links.new(tex.outputs["Color"],nodes["Principled BSDF"].inputs["Base Color"])
    return mat

strip(-width,width,-15,15,2)
pavement = model("Runway",verts,faces,[paint("Tarmac",(.09,.108,.134),.84,0),
                             paint("Chalk",(.885,.86,.76),.81,0), pad_shadow()],ids)
uv = pavement.data.uv_layers.new()
for i,l in enumerate(pavement.data.loops):
    x,y,z = verts[l.vertex_index]
    uv.data[i].uv = (x/(2*width)+.5,y/30+.5)

walls = paint("Limestone",(.53,.47,.34),.82,0)
roof = paint("Ochre",(.78,.47,.15),.67,.08)
blocks = []
for i,b in enumerate(data["blocks"]):
    outline = b["outline"]
    if outline[-1]==outline[0]:
        outline=outline[:-1]
    def ground(x,y):
        return np.interp(y,grid,[np.interp(x,grid,row) for row in h])
    base = [ground(x,y) for x,y in outline]
    z = ground(*b["center"])+b["height"]
    # Bury the skirt on the downhill side and keep the roof above uphill corners.
    top = max(z,max(base)+1)
    block = loft(f"Block{i}",[[(x,y,k) for x,y in outline] for k in (min(base)-3,top)],
                 walls,smooth=False)
    block.data.materials.append(roof)
    for face in block.data.polygons:
        if face.normal.z>.9:
            face.material_index=1
    blocks.append(block)
merge(blocks,"Buildings")
bpy.context.scene["attribution"] = data["attribution"]
bpy.ops.export_scene.gltf(filepath=str(OUT/"corridor.glb"),export_copyright=ASSET_COPYRIGHT,
                          export_format="GLB",export_yup=True,export_extras=True)
print("Patch",len(h),len(blocks),start,track[mid-40],track[mid+40])
