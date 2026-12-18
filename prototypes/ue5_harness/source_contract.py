"""Independent checks against the two original Blender GLBs, without editor dependencies.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import hashlib
import json
from pathlib import Path
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def transform(node):
    # Affine rows of T * R * S, glTF quaternion order xyzw.
    require("matrix" not in node, "This fixture reader expects Blender TRS")
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    rotation = (
        (1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y)),
        (2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x)),
        (2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y)),
    )
    scale = node.get("scale", (1, 1, 1))
    translation = node.get("translation", (0, 0, 0))
    return [(*[v*s for v, s in zip(row, scale)], t) for row, t in zip(rotation, translation)]


def positions(doc, binary, primitive, transforms):
    acc = doc["accessors"][primitive["attributes"]["POSITION"]]
    require(acc["type"] == "VEC3" and acc["componentType"] == 5126 and "sparse" not in acc,
            "Expected dense float positions")
    view = doc["bufferViews"][acc["bufferView"]]
    offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = view.get("byteStride", 12)
    for i in range(acc["count"]):
        x, y, z = struct.unpack_from("<3f", binary, offset+i*stride)
        for rows in transforms:
            x, y, z = (a*x+b*y+c*z+d for a, b, c, d in rows)
        yield (-100*z, 100*x, 100*y)


def read_source(path: Path):
    raw = path.read_bytes()
    magic, version, size, length, kind = struct.unpack_from("<4sIII4s", raw)
    require((magic, version, size, kind) == (b"glTF", 2, len(raw), b"JSON"), "Invalid GLB")
    doc = json.loads(raw[20:20+length])
    copyright = doc["asset"]["copyright"]
    for token in ("Max Shpungin", "CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/", "Section 5"):
        require(token in copyright, f"Missing {token} in {path.name}")
    require(raw[24+length:28+length] == b"BIN\0", "Missing BIN chunk")
    binary = memoryview(raw)[28+length:]
    records = {}

    def visit(index, parents, group=None):
        node = doc["nodes"][index]
        name = node["name"].replace(" ", "_")
        matrices = [transform(node), *parents]
        if "mesh" in node:
            require(name not in records, f"Ambiguous mesh name {name}")
            primitives = doc["meshes"][node["mesh"]]["primitives"]
            vertices = [v for prim in primitives for v in positions(doc, binary, prim, matrices)]
            axes = list(zip(*vertices))
            slots = [doc["materials"][prim["material"]]["name"].replace(" ", "_") for prim in primitives]
            records[name] = {
                "root": group or name,
                "bounds": [fn(axis) for fn in (min, max) for axis in axes],
                "slots": slots,
                "extras": {k: v for k, v in node.get("extras", {}).items() if k.startswith("ocs_")},
            }
        for child in node.get("children", []):
            visit(child, matrices, group or name)

    for index in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(index, [])
    controls = [r["extras"]["ocs_control_id"] for r in records.values() if r["extras"]]
    require(controls and len(set(controls)) == len(controls), "Missing or ambiguous controls")
    images = [i["name"] for i in doc.get("images", [])]
    bindings = {}
    for material in doc["materials"]:
        if "normalTexture" not in material:
            continue
        pbr = material["pbrMetallicRoughness"]
        maps = {
            "NormalTexture": material["normalTexture"],
            "OcclusionTexture": material["occlusionTexture"],
            "MetallicRoughnessTexture": pbr["metallicRoughnessTexture"],
        }
        if "baseColorTexture" in pbr:
            maps["BaseColorTexture"] = pbr["baseColorTexture"]
        bindings[material["name"].replace(" ", "_")] = {
            param: images[doc["textures"][tex["index"]]["source"]] for param, tex in maps.items()
        }
    return records, images, bindings, hashlib.sha256(raw).hexdigest()
