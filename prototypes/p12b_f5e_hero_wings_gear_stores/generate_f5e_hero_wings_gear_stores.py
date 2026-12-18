"""Headless P-12b build. Pass -- --reuse-maps during geometry iteration.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tomllib

import bpy

HERE = Path(__file__).resolve().parent
OUT = HERE/"_renders"
sys.path[:0] = [str(HERE.parents[1]/"tools/blender"),str(HERE)]
from ocs_mil_std import ASSET_COPYRIGHT
from f5e_exterior.fuselage_empennage import build_fuselage_empennage
from f5e_exterior.wings_gear_stores import build_wings_gear_stores, VENTRAL


def export(path,root=None):
    bpy.ops.object.select_all(action="DESELECT")
    if root:
        for obj in [root,*root.children_recursive]:
            obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",export_yup=True,
        export_extras=True,export_copyright=ASSET_COPYRIGHT,export_tangents=True,use_selection=bool(root))
    data = path.read_bytes()
    doc = json.loads(data[20:20+struct.unpack_from("<I",data,12)[0]])
    prims = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
    tris = sum(doc["accessors"][p["indices"]]["count"]//3 for p in prims)
    print(path.name,len(data),"bytes",tris,"triangles",len(prims),"primitives")
    print([(im["name"],doc["bufferViews"][im["bufferView"]]["byteLength"]) for im in doc["images"]])
    assert doc["asset"]["copyright"]==ASSET_COPYRIGHT
    assert all("TANGENT" in p["attributes"] for p in prims)
    assert not any(n["name"]=="NozzleBlanks" for n in doc["nodes"])
    return doc,tris,len(data)


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    manifest = tomllib.loads((HERE/"asset_manifest.toml").read_text(encoding="utf8"))
    maps = OUT/"maps"
    rebake = "--reuse-maps" not in sys.argv
    hull = build_fuselage_empennage(maps,rebake=rebake,nozzle_blanks=False,ventral_offset=VENTRAL)
    root = build_wings_gear_stores(maps,rebake=rebake,fuselage=hull)
    print("Module triangles",sum(len(o.data.loop_triangles) for o in root.children if o.type=="MESH"))
    for o in root.children:
        if o.type=="MESH" and not o.name.startswith(("J85_Feather","FixedCuff")):
            print(o.name,len(o.data.loop_triangles))
    from verification import verify
    verify(hull,root)
    if "--only-check" in sys.argv:
        return
    for top,names in [(hull,("Airframe","Fittings","Bearings","AoA_Port","Blade_Aerial","Duct_","Diverter_")),
                      (root,("WingBox","WingTransfers","NoseWell","MainWell","BrakeWell","FixedCuff","TrunnionCuff"))]:
        bpy.ops.object.select_all(action="DESELECT")
        batch = [o for o in top.children if o.name.startswith(names) or "Bearing" in o.name]
        for o in batch:
            o.select_set(True)
        bpy.context.view_layer.objects.active = batch[0]
        bpy.ops.object.join()
    doc,tris,size = export(HERE/manifest["primary_file"],root)
    combined = OUT/"combined.glb"
    export(combined)
    assert tris<=manifest["max_triangles"] and size<=manifest["max_file_bytes"]
    assert len(doc["images"])<=manifest["max_textures"]
    assert {n["name"] for n in doc["nodes"]}>=set(manifest["required_node_names"])
    for material in doc["materials"]:
        if material["name"] in ("Equipment","Wing"):
            assert material["normalTexture"]
            assert material["occlusionTexture"]["index"]==material["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"]


    subprocess.run(["python",str(HERE.parents[1]/"tools/asset_review/build_review_packet.py"),
                    "--manifest",str(HERE/"asset_manifest.toml"),"--glb",str(combined),
                    "--out",str(HERE/"review_packet.html")],check=True)


if __name__=="__main__":
    run()
