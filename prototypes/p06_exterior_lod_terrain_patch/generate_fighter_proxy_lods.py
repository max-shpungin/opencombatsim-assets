"""Build four independent exterior meshes. Run with factory-startup Blender.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import cos, sin, pi, tau, copysign
import json
from pathlib import Path
import sys
import tomllib

import bmesh
import bpy
from mathutils import Vector
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "_renders"
OUT.mkdir(exist_ok=True)
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "tools/blender"))
from ocs_loft import loft_station_profiles
from ocs_mil_std import ASSET_COPYRIGHT, load_mil_std_specs
from ocs_mil_std.pbr_bake import (
    heightfield_to_opengl_normal_rgb8, pack_orm_rgb8, verify_normal_concavity, write_rgb8_png,
)

FINISH = load_mil_std_specs()["finishes_ams_std_595"]["finishes"]
MANIFEST = tomllib.loads((HERE / "asset_manifest.toml").read_text())


def paint(name, color, rough=.5, metal=.08):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    return mat


def enamel():
    # Seam, paired fasteners and uneven satin gloss on a repeating 2 m sheet.
    verify_normal_concavity()
    n = 512
    y, x = np.mgrid[0:n, 0:n]
    dx, dy = abs((x+94) % 256-128), abs((y+136) % 256-128)
    seam = np.exp(-np.minimum(dx,dy)**2 / 1.4)
    rivet = np.exp(-((dx-4)**2 + (y % 16-8)**2) / 1.8)
    hatch = .46*np.exp(-((np.hypot(abs(x-158),abs(y-238))-15)**2) / 1.6)
    cut = np.maximum(seam, hatch) + .75*rivet
    bloom = np.sin(x*tau/n*3 + np.sin(y*tau/n*2))*np.cos(y*tau/n)
    maps = {
        "Color": (1+.023*bloom-.29*cut)[:,:,None] * np.array([161,184,198]),
        "ORM": pack_orm_rgb8(1-.27*cut, .49+.045*bloom+.1*cut, .14+.36*rivet),
        "Normal": heightfield_to_opengl_normal_rgb8(-.64*cut, n/2000, 2.6),
    }
    mat = paint("Glacier", (1,1,1), 1, 1)
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = nodes.get("Principled BSDF")
    for key, data in maps.items():
        path = write_rgb8_png(OUT / f"Skin_{key}.png", data)
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(path))
        tex.image.name = path.stem
        if key != "Color":
            tex.image.colorspace_settings.name = "Non-Color"
        col = tex.outputs["Color"]
        if key == "Color":
            link(col, bsdf.inputs["Base Color"])
        elif key == "Normal":
            nm = nodes.new("ShaderNodeNormalMap")
            link(col, nm.inputs["Color"])
            link(nm.outputs["Normal"], bsdf.inputs["Normal"])
        else:
            rgb = nodes.new("ShaderNodeSeparateColor")
            link(col, rgb.inputs[0])
            link(rgb.outputs[1], bsdf.inputs["Roughness"])
            link(rgb.outputs[2], bsdf.inputs["Metallic"])
            group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
            group.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
            ao = nodes.new("ShaderNodeGroup")
            ao.node_tree = group
            link(rgb.outputs[0], ao.inputs[0])
    return mat


def materials():
    global skin, slate, trim, dark, rubber, gold, chrome, glass, white
    skin = enamel()
    slate = paint("DeepOcean", (.057,.115,.18), .46, .19)
    trim = paint("Gull", FINISH["FS_36231_DARK_GULL_GRAY"]["linear_rgb"], .56)
    dark = paint("Graphite", FINISH["FS_37038_INSIGNIA_FLAT_BLACK"]["linear_rgb"], .68,.02)
    rubber = paint("Tyre", (.019,.024,.03), .82, 0)
    gold = paint("Saffron", (.98,.47,.04), .38)
    chrome = paint("Titanium", (.44,.50,.55), .31,.75)
    glass = paint("BlueQuartz", (.025,.105,.16), .135, .46)
    white = paint("Ice", (.78,.84,.86))


def loft(name, rings, mat, sub=0, smooth=True, pivot=(0,0,0)):
    obj = loft_station_profiles(name, rings, subd_levels=sub, material=mat)
    obj.data.name = name
    obj.location = pivot
    for vert in obj.data.vertices:
        vert.co -= Vector(pivot)
    if not smooth:
        for face in obj.data.polygons:
            face.use_smooth = False
    return obj


def power(v, shape):
    return copysign(abs(v)**shape,v)


def body(name, rows, mat, sub=0, shape=1, segments=None):
    # Each section is (longitudinal station, half width, center height, half height, lateral offset).
    n = segments or SEG
    rings = [[(x+w*power(cos(t*tau/n),shape),y,z+h*power(sin(t*tau/n),shape))
              for t in range(n)] for y,w,z,h,x in rows]
    return loft(name, rings, mat, sub)


def rod(a,b,r,mat,r2=None,n=None):
    axis = (Vector(b)-Vector(a)).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    n = n or SMALL
    return loft("Detail", [[Vector(p)+radius*(u*cos(t*tau/n)+v*sin(t*tau/n)) for t in range(n)]
                           for p,radius in [(a,r),(b,r2 or r)]], mat)


def plate(name, poly, delta, mat, pivot=(0,0,0)):
    return loft(name,[poly,[Vector(p)+Vector(delta) for p in poly]],mat,smooth=False,pivot=pivot)


def merge(parts, name, pivot=(0,0,0)):
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    obj = parts[0]
    bpy.context.view_layer.objects.active = obj
    if len(parts)>1:
        bpy.ops.object.join()
    obj.name = obj.data.name = name
    diff = obj.location-Vector(pivot)
    for v in obj.data.vertices:
        v.co += diff
    obj.location = pivot
    return obj


def hinged(obj, axis, low, high):
    # All axes are in exported glTF coordinates. Keep a neutral bind pose.
    obj["ocs_hinge"] = list(Vector(axis).normalized())
    obj["ocs_limits_deg"] = [low,high]
    obj["ocs_part"] = obj.name
    # Interchange retains scalar metadata but skips array-valued glTF extras.
    x,y,z = obj.location
    obj["ocs_motion"] = json.dumps({"pivot_m":[x,z,-y],"axis":list(obj["ocs_hinge"]),
                                    "degrees":[low,high]},separators=(",",":"))
    return obj


def fuselage():
    nose = [(6.68,.028,1.37,.019,0),(6.59,.105,1.38,.045,0),(6.32,.207,1.4,.101,0),
            (5.92,.30,1.432,.18,0),(5.52,.36,1.467,.268,0),(5.20,.403,1.5,.34,0)]
    body("Radome",nose+[(5.16,.405,1.503,.343,0),(5.05,.388,1.517,.321,0)],dark,SUB,.84)
    rod((0,6.61,1.37),(0,7.34,1.37),.028,chrome,.009)
    body("Hull", [(5.26,.383,1.497,.321,0),nose[-1],(5.16,.407,1.505,.342,0),(4.6,.456,1.55,.415,0),
        (3.65,.51,1.62,.516,0),(2.45,.524,1.65,.572,0),(1.48,.52,1.675,.60,0),
        (.75,.505,1.697,.605,0),(-.6,.476,1.70,.57,0),(-2.45,.56,1.68,.53,0),
        (-3.5,.765,1.673,.495,0),(-4.41,.78,1.68,.46,0),(-5.68,.739,1.68,.423,0),
        (-6.44,.69,1.67,.376,0),(-6.5,.67,1.67,.355,0)],skin,SUB,.76)
    body("Spine",[(2.14,.3,2.08,.28,0),(1.5,.39,2.145,.416,0),
        (1.22,.397,2.16,.402,0),(.61,.377,2.16,.35,0),(-1.6,.34,2.06,.255,0),
        (-3.5,.23,2.04,.15,0),(-5.52,.16,2.016,.093,0),(-6.62,.123,2.019,.1,0)],skin,SUB)
    # Rounded glazed hood with narrowed windscreen, transverse bows and sill.
    sections = [(3.98,.07,2.017,.05),(3.79,.252,2.042,.119),(3.21,.354,2.101,.344),
                (3.08,.375,2.113,.376),(2.81,.406,2.117,.438),(2.35,.436,2.14,.48),
                (1.89,.433,2.15,.467),(1.49,.393,2.163,.392),(1.39,.37,2.16,.33)]
    def arch(row, scale=1):
        y,w,z,h = row
        return [(w*scale*cos(i*pi/SEG),y,z+h*scale*sin(i*pi/SEG)) for i in range(SEG+1)]
    loft("Hood",[arch(r) for r in sections],glass)
    for i in [3,7]:
        y,w,z,h = sections[i]
        loft("Bow",[arch((y+d,w,z,h),1.023) for d in (-.035,.035)],slate)
    for sign in [-1,1]:
        for a,b in zip(sections,sections[1:]):
            rod((sign*a[1],a[0],a[2]),(sign*b[1],b[0],b[2]),.026,slate,n=6)
    body("Coaming",[(5.21,.056,1.835,.009,0),(4.79,.19,1.9,.037,0),
                    (4.04,.263,2.006,.064,0),(3.73,.248,2.037,.059,0)],dark,0)


def ducts(s):
    # The inboard wall of each D-section stays nearly vertical at the lip.
    def section(y, x, w, z, h, d):
        return [(s*(x+w*power(cos(t*tau/SEG),.77)*(d if cos(t*tau/SEG)<0 else 1)),
                 y,z+h*power(sin(t*tau/SEG),.79)) for t in range(SEG)]
    lip = (.66,.342,1.66,.314,.29)
    rings = [section(1.29,.665,.28,1.66,.266,.26),section(1.53,.665,.292,1.66,.272,.26),
             section(1.57,*lip),section(1.51,*lip),section(1.05,.65,.39,1.66,.344,.36),
             section(.23,.618,.42,1.66,.36,.51),section(-1.54,.55,.392,1.665,.39,.67),
             section(-2.52,.51,.36,1.669,.40,.88),section(-3.4,.46,.38,1.669,.428,1),
             section(-4.09,.406,.407,1.67,.433,1),section(-5.75,.367,.386,1.67,.387,1),
             section(-6.45,.353,.352,1.67,.357,1),section(-6.52,.353,.35,1.67,.346,1)]
    loft("Inlet",rings,skin,SUB)
    loft("Throat",[section(y,.665,.292,1.66,.27,.26) for y in (1.30,1.47)],dark,smooth=False)
    plate("Splitter",[(s*.546,y,z) for y,z in [(1.69,1.32),(1.69,1.99),(.46,2.01),(.29,1.32)]],
          (s*.023,0,0),trim)
    x = .353*s
    body("Tailpipe",[(y,r,1.67,r,x) for y,r in [(-6.43,.351),(-6.61,.349),(-6.66,.337),
         (-7.01,.307),(-7.07,.296),(-7.321,.287),(-7.341,.277),(-7.34,.252),(-7.16,.24)]],trim)
    shadow = body("ExhaustShadow",[(y,.252,1.67,.252,x) for y in (-7.28,-7.30)],dark)
    for face in shadow.data.polygons:
        face.use_smooth = False
    if LEVEL < 3:
        for y,r in [(-6.55,.357),(-6.678,.342),(-7.04,.309),(-7.28,.295)]:
            body("Band",[(p,r,1.67,r,x) for p in (y+.02,y-.02)],chrome)
        for i in range((24,16,8)[LEVEL]):
            a = i*tau/(24,16,8)[LEVEL]
            rod((x+.339*cos(a),-6.67,1.67+.339*sin(a)),
                (x+.29*cos(a),-7.3,1.67+.29*sin(a)),.007,dark,n=4)
        for j in range(7):
            x0 = (.826-.006*j)*s
            y = -3.7-.078*j
            plate("Louvre",[(x0,y,1.53),(x0,y-.033,1.53),(x0,y-.07,1.81),(x0,y-.04,1.81)],
                  (s*.021,0,0),dark)


def wing(s,side):
    # Sections share boundaries, with a narrow reveal along moving edges.
    def profile(x):
        k = (x-.72)/3.23
        return 1.61-.008*k, .14-1.48*k, -3.43+.245*k, .079-.049*k
    def foil(name, a,b, start,end, mat, moving=False, limits=(0,0)):
        def point(x,k,h):
            z,le,te,t = profile(x)
            return (x*s,le+(te-le)*k,z+t*h)
        sections=[]
        for x in (a,b):
            path = [(start[0],start[1]),(end[0],end[1]),(end[0],-end[1]),(start[0],-start[1])]
            if start[0]==0:
                path = [(0,.11),(.05,.54),*path[1:3],(.05,-.54),(0,-.11)]
            sections.append([point(x,k,h) for k,h in path])
        hinge = end[0] if start[0]==0 else start[0]
        pivot = point(a,hinge,0)
        obj = loft(name,sections,mat,smooth=False,pivot=pivot if moving else (0,0,0))
        if moving:
            slope = (point(b,hinge,0)[1]-pivot[1])/(b-a)
            hinged(obj,(1,-s*.008/3.23,-s*slope),*limits)
    foil("Wing",.72,3.95,(.15,.904),(.777,.56),skin)
    foil("Root",.72,1.25,(0,.1),(.15,.904),skin)
    foil("LeadingEdgeFlap_"+side,1.255,3.95,(0,.1),(.147,.904),skin,True,(-24,0))
    foil("TrailingEdgeFlap_"+side,.811,2.27,(.78,.56),(1,.09),skin,True,(0,20))
    foil("Aileron_"+side,2.282,3.95,(.78,.56),(1,.09),skin,True,(-35,25))
    loft("Extension",[[(s*x,le,1.626),(s*x,te,1.667),(s*x,te,1.55),(s*x,le,1.604)]
                      for x,le,te in [(.86,1.11,-.78),(1.245,.38,-.60),(1.39,-.21,-.55)]],
         skin,smooth=False)
    # Flush, inert station covers on the unarmed exterior.
    for x,title in [(1.39,"Inbd"),(2.88,"Outbd")]:
        z,le,te,t = profile(x)
        y = .46*le+.54*te
        z -= .76*t
        panel = [(s*(x+u),y+v,z) for u,v in [(-.06,.28),(.06,.28),(.072,-.24),(0,-.32),(-.072,-.24)]]
        plate("Station_"+title+"_"+side,panel,(0,0,-.021),trim,(s*x,y,z))
    tip = body("Station_Tip_"+side,[(y,w,1.602,h,s*4.001) for y,w,h in
               [(-.96,.025,.027),(-1.13,.063,.084),(-3.31,.063,.084),(-3.44,.043,.048)]],
               slate,shape=.54,segments=SMALL)
    merge([tip],tip.name,(4.001*s,-2.21,1.602))
    body("TipFlash",[(y,.064,1.602,.086,4.0*s) for y in (-1.18,-1.46)],gold,shape=.54,segments=SMALL)
    tail = loft("Stabilator_"+side,[[(s*x,le,1.56),(s*x,le-.26,z),(s*x,te,1.563),
                  (s*x,te,1.547),(s*x,le-.26,3.11-z)] for x,le,te,z in
                  [(.575,-4.49,-6.45,1.637),(2.145,-5.43,-6.31,1.59)]],skin,
                  smooth=False,pivot=(s*.645,-5.64,1.556))
    hinged(tail,(1,0,0),-20,5)


def fin():
    def slice_fin(name, sections, mat):
        return loft(name,[[(x,y,z) for x,y in [(0,le),(w,le-.19),(w*.52,te),(-w*.52,te),(-w,le-.19)]]
                          for z,le,te,w in sections],mat,smooth=False)
    slice_fin("Fin",[(1.995,-3.25,-5.87,.152),(2.27,-4.07,-5.906,.12),
                      (2.49,-4.37,-5.934,.1),(3.59,-5.11,-6.08,.068)],slate)
    slice_fin("Flash",[(3.59,-5.11,-6.08,.068),(3.76,-5.23,-6.102,.062)],gold)
    slice_fin("Cap",[(3.76,-5.23,-6.102,.062),(4.064,-5.44,-6.142,.053)],slate)
    rudder = loft("Rudder",[[(w,le,z),(.009,te,z),(-.009,te,z),(-w,le,z)]
                   for z,le,te,w in [(2.14,-5.90,-6.66,.065),(4.064,-6.156,-6.287,.027)]],
                   skin,smooth=False,pivot=(0,-5.90,2.14))
    hinged(rudder,(0,1,.256/1.924),-30,30)
    # Original geometric fin code, visible from either side.
    if LEVEL < 3:
        for s in [-1,1]:
            for digit,cy in zip(("0","6"),(-5.39-.192*s,-5.39+.192*s)):
                for i,(u,v,du,dv) in enumerate([(-.105,0,.21,.04),(-.105,.35,.21,.04),
                       (-.11,.02,.04,.35),(.07,.02,.04,.155 if digit=="6" else .35),(-.10,.172,.20,.04)]):
                    if i==4 and digit=="0":
                        continue
                    def pt(a,b):
                        return (s*(.094-.019*b+.04*(cy+s*a+5.09)),cy+s*a,2.906+b)
                    plate("FinCode",[pt(u,v),pt(u+du,v),pt(u+du,v+dv),pt(u,v+dv)],(.005*s,0,0),white)


def gear(s, side):
    main = bool(s)
    x, y, r = (s*1.905,-1.70,.331) if main else (0,3.456,.232)
    anchor = (s*1.71,y,1.59) if main else (0,y,1.23)
    axle = x-s*.097 if main else .082
    before = set(bpy.context.scene.objects)
    # Turn the tyre section around X. The crown contacts the local Z=0 plane.
    section = [(-.37,.54),(-.39,.75),(-.32,.92),(-.21,.993),(0,1),
               (.21,.993),(.32,.92),(.39,.75),(.37,.54)]
    if LEVEL>1:
        section = [(-.36,.54),(-.32,.91),(0,1),(.32,.91),(.36,.54)]
    n = (48,32,20,12)[LEVEL]
    loft("Wheel",[[(x+u*r,y+v*r*sin(i*tau/n),r+v*r*cos(i*tau/n))
                   for i in range(n)] for u,v in section],rubber)
    def hub(w,rad,mat):
        rod((x-w*r,y,r),(x+w*r,y,r),rad*r,mat,n=n)
    hub(.37,.572,chrome)
    hub(.39,.438,trim)
    hub(.43,.21,white)
    if LEVEL < 2:
        for j in range(8):
            h = y+.325*r*sin(j*tau/8)
            z = r+.325*r*cos(j*tau/8)
            rod((x-r*.411,h,z),(x+r*.411,h,z),.056*r,dark,n=6)
    knee = (axle,y+.045,.742)
    rod(anchor,knee,.071,white,.057)
    rod(knee,(axle,y,r),.042,chrome)
    rod((axle,y,r),(x,y,r),.059,white)
    rod((axle,y,.54),(axle,y,.684),.057,white)
    if LEVEL<3:
        link = (axle,y-.145,.547)
        rod((axle,y,r+.049),link,.022,trim)
        rod(link,knee,.021,trim)
        rod(knee,(anchor[0]*.73,y-.29,anchor[2]-.037),.034,white)
    xd = x-s*.18 if main else -.146
    plate("Door",[(xd,y+u,z) for u,z in [(-.31,anchor[2]),(.3,anchor[2]),(.19,.66),(-.16,.582)]],
          (.018,0,0),skin)
    title = "LandingGear_Main_"+side if main else "LandingGear_Nose"
    obj = merge([o for o in bpy.context.scene.objects if o not in before],title,anchor)
    hinged(obj, (0,0,-s) if main else (1,0,0), 0, 87 if main else 90)


def build(level):
    global LEVEL, SEG, SUB, SMALL
    LEVEL = level
    SEG, SUB, SMALL = [(32,2,16),(24,1,12),(16,0,8),(10,0,6)][level]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    materials()
    fuselage()
    fin()
    gear(0,"")
    plate("Station_CL",[(x,y,1.121) for x,y in [(-.089,-.31),(.089,-.31),(.089,.34),(-.089,.34)]],
          (0,0,.048),trim,(0,0,1.143))
    for s,side in [(-1,"L"),(1,"R")]:
        ducts(s)
        wing(s,side)
        gear(s,side)
        hinged(plate("SpeedBrake_"+side,[(x*s,y,1.173) for x,y in
                    [(.192,.31),(.56,.31),(.65,-.42),(.218,-.502)]],(0,0,.044),slate,
                    (.192*s,.31,1.19)),(1,0,0),0,48)
    scene = bpy.context.scene
    fixed = [o for o in scene.objects if "ocs_hinge" not in o and not o.name.startswith("Station_")]
    merge(fixed,"Airframe")
    assert set(MANIFEST["required_node_names"]) <= set(scene.objects.keys())
    # Box projection per face keeps density constant on vertical and horizontal panels.
    for ob in scene.objects:
        mesh = ob.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        layer = mesh.uv_layers.new(name="SkinUV")
        for f in mesh.polygons:
            axis = max(range(3),key=lambda i:abs(f.normal[i]))
            a,b = ((1,2),(0,2),(0,1))[axis]
            for i in f.loop_indices:
                p = mesh.vertices[mesh.loops[i].vertex_index].co+ob.location
                layer.data[i].uv = (.5*p[a],.5*p[b])
    filename = HERE / MANIFEST["lods"][level]["file"]
    bpy.ops.export_scene.gltf(filepath=str(filename),export_format="GLB",export_yup=True,
                              export_extras=True,export_tangents=True,export_copyright=ASSET_COPYRIGHT)
    print("Exported",filename)


if __name__ == "__main__":
    for tier in range(4):
        build(tier)
