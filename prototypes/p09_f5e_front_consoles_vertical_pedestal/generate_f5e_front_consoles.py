"""Run blender -b --factory-startup --python-exit-code 1 -t 1 -P <this file>.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from pathlib import Path
import struct
import sys
import tomllib

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "tools/blender"))
from f5e_cockpit.front_consoles_pedestal import ORIGINS, SPEC, build_front_consoles_pedestal
from ocs_mil_std import ASSET_COPYRIGHT


def pack_static_materials(path):
    """Remove unused vertex attributes on solid colours only, without extensions.

    Blender exports UVs and tangents on all primitives sharing a mesh with
    a mapped panel. Keep the authored normal maps at their full resolution
    and omit those two streams only for the constant-colour fittings.
    """
    data = path.read_bytes()
    end = 20 + struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:end])
    assert not {"animations", "skins", "extensionsUsed"} & doc.keys()
    binary = memoryview(data)[end+8:]
    accessors = doc["accessors"]
    used = set()
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            material = doc["materials"][prim["material"]]
            fields = material.keys() | material["pbrMetallicRoughness"].keys()
            if not any(key.endswith("Texture") for key in fields):
                attrs.pop("TANGENT", None)
                attrs.pop("TEXCOORD_0", None)
            used.update(attrs.values())
            used.add(prim["indices"])
    remap = {old: new for new, old in enumerate(sorted(used))}
    doc["accessors"] = [accessors[i] for i in sorted(used)]
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            prim["attributes"] = {k: remap[v] for k, v in prim["attributes"].items()}
            prim["indices"] = remap[prim["indices"]]
    refs = doc["accessors"] + doc["images"]
    views, compact = [], bytearray()
    indices = {}
    for i in sorted({r["bufferView"] for r in refs}):
        view = doc["bufferViews"][i]
        start = view.get("byteOffset", 0)
        view["byteOffset"] = len(compact)
        compact.extend(binary[start:start+view["byteLength"]])
        compact.extend(b"\0" * (-len(compact) % 4))
        indices[i] = len(views)
        views.append(view)
    for ref in refs:
        ref["bufferView"] = indices[ref["bufferView"]]
    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(compact)}]
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28+len(header)+len(compact), len(header), b"JSON")
                     + header + struct.pack("<I4s", len(compact), b"BIN\0") + compact)


def verify(path, manifest):
    data = path.read_bytes()
    gltf = json.loads(data[20:20+struct.unpack_from("<I", data, 12)[0]])
    assert gltf["asset"]["copyright"] == ASSET_COPYRIGHT
    by_name = {n["name"]: n for n in gltf["nodes"] if "mesh" in n}
    for name, (x, y, z) in ORIGINS.items():
        assert np.allclose(by_name[name]["translation"], (x, z, -y))
    controls = {}
    for node in by_name.values():
        extras = node.get("extras", {})
        if key := extras.get("ocs_control_id"):
            assert key not in controls
            controls[key] = extras
    for key in manifest["required_control_ids"]:
        for k, value in SPEC[key].items():
            if k.startswith("ocs_"):
                assert controls[key][k] == value, (key, k)
    tris = 0
    for mesh in gltf["meshes"]:
        for p in mesh["primitives"]:
            tris += gltf["accessors"][p["indices"]]["count"]//3
            mat = gltf["materials"][p["material"]]
            if "normalTexture" in mat:
                assert {"TEXCOORD_0", "TANGENT"} <= p["attributes"].keys()
                assert mat["occlusionTexture"]["index"] == mat["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"]
    print("Verified all seven scoped controls, three datums, Gate 1D, tangents and ORM")
    print(f"{tris:,} triangles, {len(controls)} controls, {len(gltf['textures'])} textures, {len(data):,} bytes")
    for image in gltf["images"]:
        print(image["name"], gltf["bufferViews"][image["bufferView"]]["byteLength"])
    assert tris <= manifest["max_triangles"]
    assert len(gltf["textures"]) <= manifest["max_textures"]
    assert len(data) <= manifest["max_file_bytes"]


if __name__ == "__main__":
    manifest = tomllib.loads((HERE / "asset_manifest.toml").read_text("utf8"))
    path = HERE / manifest["primary_file"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    build_front_consoles_pedestal(HERE / "_renders", preset="assembly")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True,
                              export_extras=True, export_copyright=ASSET_COPYRIGHT,
                              export_texcoords=True, export_normals=True, export_tangents=True,
                              export_animations=False, export_image_format="AUTO")
    pack_static_materials(path)
    verify(path, manifest)
