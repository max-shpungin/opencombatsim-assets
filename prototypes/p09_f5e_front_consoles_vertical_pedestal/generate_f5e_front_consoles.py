"""Run blender -b --factory-startup --python-exit-code 1 -t 1 -P <this file>.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import radians
from pathlib import Path
import struct
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Matrix
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "tools/blender"))
from f5e_cockpit.front_consoles_pedestal import ORIGINS, SPEC, build_front_consoles_pedestal
from ocs_mil_std import ASSET_COPYRIGHT


def verify_clearance(objects):
    """Exercise each moving channel against its bat and the adjacent taxi switch."""
    bpy.context.view_layer.update()
    parts = {o["ocs_control_id"]: o for o in objects if "ocs_control_id" in o}

    def pose(obj, angle):
        frame = obj.matrix_world @ Matrix.Rotation(radians(angle), 4, "X")
        return BVHTree.FromPolygons([frame @ v.co for v in obj.data.vertices],
                                    [tuple(f.vertices) for f in obj.data.polygons])

    pairs = {
        "master_arm_guard": ("master_arm_sw",),
        "fuel_shutoff_l_guard": ("fuel_shutoff_l_sw", "landing_taxi_light_sw"),
        "fuel_shutoff_r_guard": ("fuel_shutoff_r_sw", "landing_taxi_light_sw"),
        "cabin_press_guard": ("cabin_press_ram_dump_sw",),
        "flare_jettison_guard": ("flare_jettison_sw",),
    }
    checks = 0
    by_name = {o.name: o for o in objects}
    console_l = by_name["Console_left"]
    console_bvh = BVHTree.FromPolygons([console_l.matrix_world @ v.co for v in console_l.data.vertices],
                                       [tuple(f.vertices) for f in console_l.data.polygons])
    for name, neighbours in pairs.items():
        guard = parts[name]
        assert guard["ocs_axis"] == "x" and guard["ocs_sound_profile"] == "guard_cover_flip"
        for key in neighbours:
            bat = parts[key]
            throw = bat["ocs_range_deg"] / 2
            bats = [(a, pose(bat, a)) for a in np.linspace(-throw, throw, 1 + round(2*throw))]
            for angle in np.linspace(0, guard["ocs_range_deg"], 106):
                cover = pose(guard, angle)
                if name.startswith("fuel_shutoff_"):
                    assert not cover.overlap(console_bvh), (name, angle, "Console_left")
                for tilt, lever in bats:
                    assert not cover.overlap(lever), (name, angle, key, tilt)
                    checks += 1
    print(f"All 5 guard channels cleared their toggle bats and Console_left in {checks:,} sampled pose pairs.")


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
    # Separate emissive lenses use one shared atlas. Blender may emit an
    # identical sampler/image binding for every material that references it.
    textures, lookup = [], {}
    for old, texture in enumerate(doc["textures"]):
        if texture not in textures:
            textures.append(texture)
        lookup[old] = textures.index(texture)
    for mat in doc["materials"]:
        for field in (mat, mat.get("pbrMetallicRoughness", {})):
            for name, texture in field.items():
                if name.endswith("Texture"):
                    assert texture.get("texCoord", 0) == 0, mat["name"]
                    texture["index"] = lookup[texture["index"]]
    doc["textures"] = textures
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
    # Identical bats, lens surrounds and knobs have independent pivots.
    # Reuse immutable vertex/index streams only on exact metadata and byte
    # equality. Keep all node IDs, materials and mesh instances distinct.
    streams, remap = {}, {}
    doc["accessors"] = []
    for i in sorted(used):
        accessor = accessors[i].copy()
        desc = doc["bufferViews"][accessor.pop("bufferView")].copy()
        start = desc.pop("byteOffset", 0)
        key = (json.dumps([desc, accessor], sort_keys=True), binary[start:start+desc["byteLength"]])
        if key not in streams:
            streams[key] = len(doc["accessors"])
            doc["accessors"].append(accessors[i])
        remap[i] = streams[key]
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
    assert set(manifest["required_node_names"]) <= by_name.keys()
    static = sum(len(gltf["meshes"][n["mesh"]]["primitives"]) for n in by_name.values()
                 if not n.get("extras", {}).get("ocs_control_id"))
    print(f"{static} static primitives")
    assert static <= 30
    lamps = []
    for key, row in controls.items():
        assert row["ocs_seat_id"] == 0 and row["ocs_sound_profile"]
        assert row["ocs_axis"] in "xyz" and "ocs_range_deg" in row and row["ocs_detents"]
        if row["ocs_control_kind"] == "guard":
            assert row["ocs_range_deg"] == -105 and row["ocs_detents"] == "0.0,1.0"
        if key.startswith("caution_lamp_") and row["ocs_control_kind"] == "indicator_lamp":
            assert row["ocs_sound_profile"] == "silent_lamp"
            prims = gltf["meshes"][by_name[key]["mesh"]]["primitives"]
            lens, = [p["material"] for p in prims if "ocs_lens_rgb" in gltf["materials"][p["material"]].get("extras", {})]
            lamps.append(lens)
    assert len(lamps) == len(set(lamps)) == 20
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
        if image["name"] in ("Console_Normal", "Console_Color"):
            side = 2048 if image["name"] == "Console_Normal" else 4096
            offset = 28+struct.unpack_from("<I", data, 12)[0]+gltf["bufferViews"][image["bufferView"]]["byteOffset"]
            assert struct.unpack_from(">II", data, offset+16) == (side, side)
    assert tris <= manifest["max_triangles"]
    assert len(gltf["textures"]) <= manifest["max_textures"]
    assert len(data) <= min(4_500_000, manifest["max_file_bytes"])


if __name__ == "__main__":
    manifest = tomllib.loads((HERE / "asset_manifest.toml").read_text("utf8"))
    path = HERE / manifest["primary_file"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    objects = build_front_consoles_pedestal(HERE / "_renders", preset="assembly")
    verify_clearance(objects)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True,
                              export_extras=True, export_copyright=ASSET_COPYRIGHT,
                              export_texcoords=True, export_normals=True, export_tangents=True,
                              export_animations=False, export_image_format="AUTO")
    pack_static_materials(path)
    verify(path, manifest)
