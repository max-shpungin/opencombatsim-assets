"""Generate the F-5E exterior. Run in Blender with host python on PATH.
Optional arguments after -- are --reuse-maps and --render.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import pi, radians
from pathlib import Path
import struct
import sys
import tomllib

import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
OUT = HERE/"_renders"
sys.path.insert(0,str(HERE.parents[1]/"tools/blender"))
from ocs_mil_std import ASSET_COPYRIGHT
from f5e_exterior import HULL,F5E,F5F,STAB_AXIS_D
from f5e_exterior.fuselage_empennage import (
    build_fuselage_empennage, nose, forward, aft_side, arch_dims, LOW, HIGH,
)
sys.path.insert(0,str(HERE))


def check_motion():
    objects = bpy.context.scene.objects
    def tree(objs,transform=Matrix.Identity(4)):
        verts,faces = [],[]
        for obj in objs:
            base = len(verts)
            mat = transform @ obj.matrix_world
            verts.extend(mat@v.co for v in obj.data.vertices)
            faces.extend([base+i for i in t.vertices] for t in obj.data.loop_triangles)
        return BVHTree.FromPolygons(verts,faces,all_triangles=True)

    moving = ("Stabilator_L","Stabilator_R","Rudder")
    fixed = {o.name:tree([o]) for o in objects if o.type=="MESH" and o.name not in (*moving,"Bearings")}
    hull = fixed["Airframe"]
    for blade in (o for o in objects if o.name.startswith("Blade_Aerial")):
        up = int(blade["root_up"])
        depths = []
        for vertex in list(blade.data.vertices)[:blade["root_count"]]:
            point = blade.matrix_world@vertex.co
            delta = Vector((0,0,up))
            hit = hull.ray_cast(point+delta*.05,-delta)[0]
            assert hit is not None
            depths.append((hit-point).dot(delta))
        print(blade.name,"minimum embed mm",min(depths)*1000)
        assert min(depths)>.002
    # Sample the actual loft radii, including the transition at the probe.
    for label,j,axis,sign in [("belly",0,1,-1),("width",LOW*pi/(2*1.92),0,1),
                              ("crown",LOW+HIGH,1,1)]:
        step = .001
        values = [sign*forward(.59+i*step,j)[axis] for i in range(1211)]
        tangents = [(b-a)/step for a,b in zip(values,values[1:])]
        curvature = [(r-l)/step for l,r in zip(tangents,tangents[1:])]
        assert max(curvature)<=0 and min(tangents)>0
        print("Radome",label,"largest second derivative",max(curvature))
    step = 1e-5
    chin = [forward(1.8+i*step,0)[1] for i in (-1,0,1)]
    assert abs(chin[2]-2*chin[1]+chin[0])/step<1e-4
    keel = [min(aft_side(9.4+i*.01,j/LOW)[1] for j in range(10)) for i in range(491)]
    assert all(a<=b for a,b in zip(keel,keel[1:]))
    print("Tangent chin and rising boat-tail keel OK")
    for side,label in ((1,"R"),(-1,"L")):
        # The stringer runs below both metal bows at the glazing edge.
        for d,station in ((5.09,5.09),(6.34,6.34-.255)):
            w,z,_ = arch_dims(d)
            hit = fixed["Fittings"].ray_cast(F5E.point(side*(w-.015),station,z-.05),(0,0,1))[0]
            assert hit and z-.04<=hit.z<=z-.018,(label,d,hit)
        # Both lateral edges of the diverter must be buried. Cast vertical
        # rays through the full width of the stand-off channel as well.
        ramp = fixed["Diverter_"+label]
        assert not ramp.overlap(fixed["RecessLiner"]),label
        duct = fixed["Duct_"+label]
        for i in range(100):
            for j in range(20):
                at = Vector(F5E.point(side*(.421+.0047*j),6.21+.0097*i,1.51))
                for direction in ((0,0,-1),(side*.15,.54,-1),(-side*.25,-.31,1)):
                    start = at-Vector(direction)
                    assert ramp.ray_cast(start,direction)[0] is not None,(label,at,direction)
        # At each slice compare the extents of the three solids. Closed
        # meshes alone would still permit a channel between them.
        def span(tree,origin,direction):
            hit = tree.ray_cast(origin,(direction,0,0))[0]
            assert hit is not None,(label,origin,direction)
            return side*hit.x
        gaps = []
        for i in range(101):
            d = 6.2+.0097*i
            for j in range(34):
                z = 1.17+.02*j
                left = F5E.point(0,d,z)
                right = F5E.point(side,d,z)
                waist,wall = span(hull,right,-side),span(duct,left,side)
                inner,outer = span(ramp,left,side),span(ramp,right,-side)
                gaps.append((max(inner-waist,wall-outer),d,z,waist,wall,inner,outer))
        print(label,"6000 diverter rays,",len(gaps),"junctions, minimum overlap mm",-1000*max(gaps)[0])
        assert max(gaps)[0]<0,max(gaps)
        # A straight sightline through the mouth must reach the spinner,
        # with no residual cross-section or return plate across the duct.
        eye = Vector(F5E.point(side*.655,6.09,1.495))
        axis = (Vector(F5E.point(side*.567,7.91,1.495))-eye).normalized()
        dist = fixed["Fittings"].ray_cast(eye,axis)[3]
        assert dist and 1.70<dist<1.88,(label,dist)
        for part in (hull,ramp,duct):
            assert part.ray_cast(eye,axis,dist)[0] is None,label
        print("Clear sightline to compressor",label,dist)
    assert not hull.overlap(fixed["RecessLiner"])
    assert not hull.overlap(fixed["Markings"])
    assert not fixed["VerticalFin"].overlap(fixed["Markings"])
    for i in range(195):
        d = 4.32+i*.01
        if 5.06-1e-6<=d<=5.12+1e-6:
            continue  # Fixed windscreen bow.
        below = hull.ray_cast(F5E.point(0,d,3),(0,0,-1))[0]
        assert below and below.z<1.10, (d,below)
    print("Clear bay, recessed liner and conformal markings OK")
    for name in ("TailplanePivot","Rudder"):
        obj = objects[name]
        yaw = name=="Rudder"
        motion = json.loads(obj["ocs_motion"])
        nodes = [obj] if yaw else list(obj.children)
        pivot = obj.matrix_world.translation
        gltf = lambda p: Vector((p.x,p.z,-p.y))
        v = Vector((0,-.45,0))
        clearances = []
        for angle in range(min(motion["travel"]),max(motion["travel"])+1):
            rot = Matrix.Rotation(radians(angle),4,"Z" if yaw else "X")
            delta = rot@v-v
            assert (gltf(rot@v)-Matrix.Rotation(radians(angle),4,Vector(motion["axis"]))@gltf(v)).length<1e-6
            assert not angle or (delta.x if yaw else -delta.z)*angle>0
            mx = Matrix.Translation(pivot)@rot@Matrix.Translation(-pivot)
            current = tree(nodes,mx)
            if not yaw:
                for blade in nodes:
                    side = 1 if blade.name.endswith("_R") else -1
                    for i in range(49):
                        a = blade.data.vertices[i].co
                        b = blade.data.vertices[(i+1)%49].co
                        for vtx in (a,a.lerp(b,.5)):
                            p = mx@blade.matrix_world@vtx
                            _,_,_,distance = hull.ray_cast(p,(-side,0,0))
                            assert distance and .001<distance<=.020,(blade.name,angle,p,distance)
                            clearances.append(distance)
            for label,other in fixed.items():
                hits = current.overlap(other)
                assert not hits,(name,angle,label,len(hits))
        print("BVH OK",name,motion)
        if clearances:
            print("Root clearance mm",min(clearances)*1000,max(clearances)*1000,len(clearances),"casts")
    assert abs(objects["TailplanePivot"].location.y-F5E.y(STAB_AXIS_D))<1e-6


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    manifest = tomllib.loads((HERE/"asset_manifest.toml").read_text(encoding="utf8"))
    build_fuselage_empennage(OUT/"maps",rebake="--reuse-maps" not in sys.argv)
    for obj in bpy.context.scene.objects:
        if obj.type=="MESH":
            print(obj.name,len(obj.data.loop_triangles))
    assert abs(F5F.length-15.748)<1e-6 and abs(F5F.nose_axle_d-4.015)<1e-6
    slopes = [(nose(b[0])-nose(a[0]))/(b[0]-a[0]) for a,b in zip(HULL[1:10],HULL[2:11])]
    assert all(a+1e-10>=b>0 for a,b in zip(slopes,slopes[1:]))
    check_motion()
    # Consolidate the static installation after testing the bearing exclusions.
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.context.scene.objects:
        if obj.name in ("Airframe","Fittings","Bearings","AoA_Port") or obj.name.startswith(("Blade_Aerial","Duct_","Diverter_")):
            obj.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["Airframe"]
    bpy.ops.object.join()
    glb = HERE/manifest["primary_file"]
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",export_yup=True,
                              export_extras=True,export_copyright=ASSET_COPYRIGHT,
                              export_tangents=True)
    data = glb.read_bytes()
    doc = json.loads(data[20:20+struct.unpack_from("<I",data,12)[0]])
    prims = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
    tris = sum(doc["accessors"][p["indices"]]["count"]//3 for p in prims)
    print("GLB",len(data),"bytes",tris,"triangles",len(prims),"primitives")
    print([(im["name"],doc["bufferViews"][im["bufferView"]]["byteLength"]) for im in doc["images"]])
    assert doc["asset"]["copyright"]==ASSET_COPYRIGHT
    nodes = {n["name"]:n for n in doc["nodes"]}
    x,y,z = F5E.h_point
    socket = nodes["PilotSocket_Front"]
    assert "mesh" not in socket and (Vector(socket["translation"])-Vector((x,z,-y))).length<1e-6
    assert {doc["nodes"][i]["name"] for i in nodes["TailplanePivot"]["children"]}=={"Stabilator_L","Stabilator_R"}
    skin = next(m for m in doc["materials"] if m["name"]=="Weathered alloy")
    assert skin["occlusionTexture"]["index"]==skin["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"]
    assert "normalTexture" in skin
    assert len(doc["images"])==5 and tris<=manifest["max_triangles"]
    assert len(data)<=manifest["max_file_bytes"]
    assert all("TANGENT" in p["attributes"] for p in prims)
    if "--render" in sys.argv:
        from inspection import inspect
        inspect(glb,OUT)


if __name__=="__main__":
    run()
