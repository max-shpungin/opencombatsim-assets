# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Make one portable review GLB from the tested assembly, without the fit gauges."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

OUT = Path(__file__).resolve().parent/"_renders"
TARGET = OUT/"F-5E-1986-Whole-Aircraft-v3.glb"
if "--whole" in sys.argv:
    OUT = OUT.parents[1]/"whole_aircraft"/"_renders"
    TARGET = OUT/"F-5E-1986-Whole-Aircraft-v4.glb"
elif "--canopy" in sys.argv:
    OUT = OUT.parents[1]/"canopy"/"_renders"
    TARGET = OUT/"F-5E-1986-Whole-Aircraft-v5.glb"
elif "--underside" in sys.argv:
    OUT = OUT.parents[1]/"underside"/"_renders"
    TARGET = OUT/"F-5E-1986-Whole-Aircraft-v6.glb"
elif "--closure" in sys.argv:
    OUT = OUT.parents[1]/"closure"/"_renders"
    TARGET = OUT/"F-5E-1986-Whole-Aircraft-v7.glb"


def pack():
    raw = (OUT/"F5E.glb").read_bytes()
    assert hashlib.sha256(raw).hexdigest()==json.loads((OUT/"doors.json").read_bytes())["sha256"]
    magic,version,length,n,kind = struct.unpack_from("<4sIII4s",raw)
    assert (magic,version,length,kind)==(b"glTF",2,len(raw),b"JSON")
    doc = json.loads(raw[20:20+n])
    assert doc["asset"]["copyright"] in (OUT.parents[3]/"AGENTS.md").read_text(encoding="utf8")
    assert all("uri" not in v for v in doc["images"]+doc["buffers"])
    assert "animations" not in doc and "skins" not in doc and len(doc["buffers"])==1
    binary = raw[28+n:]
    payload = bytearray()

    def keep(key, used):
        old = doc[key]
        ids = sorted(set(used))
        doc[key] = [old[i] for i in ids]
        return {old:new for new,old in enumerate(ids)}

    # Preserve each station and all aircraft vertex data. Only the seven
    # separate clearance solids are absent from the owner's review variant.
    omit = {i for i,node in enumerate(doc["nodes"]) if node["name"].startswith("Gauge_")}
    assert len(omit)==7 and not any("children" in doc["nodes"][i] for i in omit)
    nodes = keep("nodes", set(range(len(doc["nodes"])))-omit)
    meshes = keep("meshes", (v["mesh"] for v in doc["nodes"] if "mesh" in v))
    for scene in doc["scenes"]:
        scene["nodes"] = [nodes[i] for i in scene["nodes"]]
    for node in doc["nodes"]:
        if "mesh" in node:
            node["mesh"] = meshes[node["mesh"]]
        kids = [nodes[i] for i in node.pop("children", []) if i not in omit]
        if kids:
            node["children"] = kids
    primitives = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
    used = keep("accessors", (i for p in primitives for i in [p["indices"],*p["attributes"].values()]))
    for p in primitives:
        p["indices"] = used[p["indices"]]
        p["attributes"] = {k:used[i] for k,i in p["attributes"].items()}
    refs = doc["accessors"]+doc["images"]
    views = keep("bufferViews",(a["bufferView"] for a in refs))
    for a in refs:
        a["bufferView"] = views[a["bufferView"]]

    def append(data):
        offset = len(payload)
        payload.extend(data)
        payload.extend(bytes(-len(payload)%4))
        return offset

    for view in doc["bufferViews"]:
        start = view.get("byteOffset",0)
        view["byteOffset"] = append(binary[start:start+view["byteLength"]])

    def keys(values,count,kind,**extra):
        data = struct.pack("<%df"%len(values),*values)
        doc["bufferViews"].append(dict(buffer=0,byteLength=len(data),byteOffset=append(data)))
        doc["accessors"].append(dict(bufferView=len(doc["bufferViews"])-1,componentType=5126,
                                     type=kind,count=count,**extra))
        return len(doc["accessors"])-1

    # Deliberately slow review loop, in seconds. No cockpit or firing simulation.
    times = [0,1,1.5,2,3,3.5,4,5]
    clock = keys(times,len(times),"SCALAR",min=[0],max=[5])
    clip = dict(name="Gun gas deflectors - slow inspection",samplers=[],channels=[])
    for i,node in enumerate(doc["nodes"]):
        if not node["name"].startswith("GunGasDeflector_"):
            continue
        assert "rotation" not in node and "matrix" not in node
        law = json.loads(node["extras"]["ocs_motion"])
        axis = law["axis"]
        assert abs(math.hypot(*axis)-1)<1e-6
        rotations = []
        for t in (0,0,.5,1,1,.5,0,0):
            angle = math.radians(t*law["travel"][1])/2
            rotations.extend([v*math.sin(angle) for v in axis]+[math.cos(angle)])
        track = keys(rotations,len(times),"VEC4")
        clip["channels"].append(dict(sampler=len(clip["samplers"]),target=dict(node=i,path="rotation")))
        clip["samplers"].append(dict(input=clock,output=track,interpolation="LINEAR"))
    assert len(clip["channels"])==2
    doc["animations"] = [clip]
    doc["buffers"][0]["byteLength"] = len(payload)
    metadata = json.dumps(doc,separators=(",",":")).encode()
    metadata += b" "*(-len(metadata)%4)
    data = (struct.pack("<4sIII4s",b"glTF",2,28+len(metadata)+len(payload),len(metadata),b"JSON")
            + metadata + struct.pack("<I4s",len(payload),b"BIN\0") + payload)
    TARGET.write_bytes(data)
    print(TARGET,len(data),hashlib.sha256(data).hexdigest())
    print(len(doc["nodes"]),"nodes",len(primitives),"primitives",
          sum(doc["accessors"][p["indices"]]["count"]//3 for p in primitives),"triangles")


if __name__ == "__main__":
    pack()
