"""Extract the existing P-02 control geometry for the native UE pick test.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import hashlib
import json
from pathlib import Path
import struct

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
SCRATCH = TASK / "_renders"
GLB = ROOT / "prototypes/p02_f5e_gear_flap_panel/f5e_gear_flap_panel.glb"
LAMP_IDS = ["gear_down_lamp_" + key for key in ("n", "l", "r")]


def extract():
    data = GLB.read_bytes()
    magic, version, size, length, kind = struct.unpack_from("<4sIII4s", data)
    if (magic, version, size, kind) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError("Expected the P-02 binary glTF")
    doc = json.loads(data[20:20+length])
    if not all(s in doc["asset"]["copyright"] for s in (
        "Max Shpungin", "CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/", "Section 5"
    )):
        raise ValueError("Gate 1D notice missing")
    blob = memoryview(data)[28+length:]

    def values(index, expected):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        fmt = struct.Struct("<" + {5126: "fff", 5123: "H", 5125: "I", 5121: "B"}[a["componentType"]])
        if a["type"] != expected or "sparse" in a or view["buffer"] != 0:
            raise ValueError("Unexpected P-02 accessor")
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        for i in range(a["count"]):
            yield fmt.unpack_from(blob, start + i * view.get("byteStride", fmt.size))

    nodes = doc["nodes"]
    panel = next(n for n in nodes if n["name"] == "landing_gear_subpanel")
    children = {nodes[i]["extras"]["ocs_control_id"]: nodes[i] for i in panel["children"]}
    handle = children["gear_handle"]
    spec = handle["extras"]
    if (spec["ocs_axis"], spec["ocs_control_kind"], spec["ocs_range_deg"], spec["ocs_seat_id"]) != (
            "x", "toggle_2pos", 42, 0):
        raise ValueError("P-02 hinge contract changed")
    hub = next(nodes[i] for i in handle["children"] if nodes[i]["name"] == "gear_warning_lamp")

    def ue(point):
        x, y, z = point
        return [-100*z, 100*x, 100*y]

    meshes = []
    for key in ["gear_handle", *LAMP_IDS]:
        node = children[key]
        if "rotation" in node or "scale" in node or "matrix" in node:
            raise ValueError("Expected translation-only nodes relative to the P-02 panel")
        if key in LAMP_IDS and node["extras"]["ocs_control_kind"] != "indicator_lamp":
            raise ValueError("Lamp binding lost")
        pos, triangles = [], []
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if prim.get("mode", 4) != 4:
                raise ValueError("Expected triangle list")
            base = len(pos)
            pos.extend(ue(p) for p in values(prim["attributes"]["POSITION"], "VEC3"))
            triangles.extend(base + i for i, in values(prim["indices"], "SCALAR"))
        if not triangles or len(triangles) % 3 or max(triangles) >= len(pos):
            raise ValueError("Bad index buffer")
        meshes.append({"id": key, "origin": ue(node["translation"]), "points": pos, "indices": triangles})
    fixture = dict(control=spec, grip=ue(hub["translation"]), meshes=meshes)
    SCRATCH.mkdir(exist_ok=True)
    (SCRATCH / "panel.json").write_text(json.dumps(fixture, allow_nan=False), encoding="utf-8")
    return dict(file=GLB.name, sha256=hashlib.sha256(data).hexdigest(), control=spec,
                lamps=LAMP_IDS, triangles={m["id"]: len(m["indices"]) // 3 for m in meshes})


if __name__ == "__main__":
    print(extract())
