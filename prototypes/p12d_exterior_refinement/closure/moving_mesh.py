# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Separate articulated pieces of the frozen v7 inspection GLB without a mesh re-export."""
from pathlib import Path
import hashlib
import json
import struct

import numpy as np

OUT = Path(__file__).resolve().parent/"_renders"
SOURCE = OUT/"F-5E-1986-Whole-Aircraft-v7.glb"
TARGET = OUT/"F-5E-1986-Exterior-Motion-v7.glb"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unpack(path):
    data = path.read_bytes()
    magic,version,length,size,tag = struct.unpack_from("<4sIII4s",data)
    assert (magic,version,length,tag)==(b"glTF",2,len(data),b"JSON")
    size_bin,kind = struct.unpack_from("<I4s",data,20+size)
    assert kind==b"BIN\0" and length==28+size+size_bin
    return json.loads(data[20:20+size]),data[28+size:]


def array(doc,blob,index):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    dtype = {5126:"<f4",5123:"<u2",5125:"<u4"}[a["componentType"]]
    assert "byteStride" not in view and not a.get("byteOffset",0)
    assert view["byteLength"]%np.dtype(dtype).itemsize==0
    return np.frombuffer(blob,dtype=dtype,offset=view.get("byteOffset",0),
                         count=view["byteLength"]//np.dtype(dtype).itemsize).reshape(a["count"],-1)


def islands(tris):
    # Weld coincident corners across material and tangent splits for selection only.
    _,inverse = np.unique(tris.reshape(-1,3).round(6),axis=0,return_inverse=True)
    ids = inverse.reshape(-1,3)
    parent = np.arange(ids.max()+1)
    while True:
        idx = parent[ids]
        if (idx==idx[:,:1]).all():
            break
        np.minimum.at(parent,idx,idx.min(axis=1)[:,None])
        parent = parent[parent]
    label = parent[ids[:,0]]
    return [np.flatnonzero(label==i) for i in np.unique(label)]


def select(name,tris):
    """Classify complete manufactured parts in the original glTF local metres."""
    tags = np.zeros(len(tris),dtype=int)
    if name=="Fittings_Hook":
        # The shank, shoe and jaw pivot between the two fixed cheeks.
        for g in islands(tris):
            p = tris[g].reshape(-1,3)
            if p[:,2].max()>4.82:
                tags[g] = 1
            if len(g)==32 and p[:,2].max()<4:
                pivot = (p.max(0)+p.min(0))*.5
        return tags,[("Hook_arm",pivot)]
    if name=="Fittings_StarterDoor":
        # The door and backing touch at two corners. The fixed gasket and
        # three hinges remain on the belly. The inset hatch travels with the panel.
        for g in islands(tris):
            if len(g)==88:
                # v7 emits both 8-sided rings before the triangulated caps.
                # The top of the fixed seal and middle of the moving panel
                # coincide. Their facets share coordinates at that contour.
                tags[g[34:68]] = 1
                tags[g[78:88]] = 1
            elif len(g)!=28:
                tags[g] = 1
        assert tags.sum()==160
        return tags,[("Starter_leaf",(-.437,1.0764,4.7015))]
    if name=="Fittings":
        # Spinner, hub bolts and the 28 aft blades. Retain the 13 stators,
        # the case and the outer fasteners. Rotor radius is 180 mm.
        centres = [("Compressor_"+label,(side*.567,1.495,.6695))
                   for label,side in (("L",-1),("R",1))]
        for g in islands(tris):
            for n,(_,c) in enumerate(centres,1):
                p = tris[g].reshape(-1,3)-c
                if np.abs(p).max()<.2 and (len(g) in (16,504) or
                                           (len(g)==24 and p[:,2].max()<-.17)):
                    tags[g] = n
        return tags,centres
    nose = name=="NoseSlider"
    centre = (0,-1.006,0) if nose else (.295 if name.endswith("_R") else -.295,-.957,0)
    for g in islands(tris):
        p = tris[g].reshape(-1,3)-centre
        # Keep axle, fork and brake pack caliper stationary.
        if len(g) in (2016,2240,2560) or (len(g)==24 and np.abs(p).max()<.106):
            tags[g] = 1
    return tags,[("Wheel_Nose" if nose else "Wheel_Main_"+name[-1],centre)]


def assemble(tracks):
    doc,blob = unpack(SOURCE)
    assert doc["asset"]["copyright"] in (OUT.parents[3]/"AGENTS.md").read_text(encoding="utf8")
    nodes = doc["nodes"]
    access = doc["accessors"]
    views = doc["bufferViews"]
    blocks = [blob[v["byteOffset"]:v["byteOffset"]+v["byteLength"]] for v in views]
    old, = doc.pop("animations")
    assert {s[k] for s in old["samplers"] for k in ("input","output")}==set(range(len(access)-3,len(access)))
    assert [a["bufferView"] for a in access[-3:]]==list(range(len(views)-3,len(views)))
    del access[-3:],views[-3:],blocks[-3:]

    def store(values,kind,index=None,target=None,bounds=False):
        values = np.ascontiguousarray(values)
        raw = values.tobytes()
        if index is None:
            index = len(access)
            access.append(dict(bufferView=len(views)))
            views.append(dict(buffer=0))
            blocks.append(None)
        a = access[index]
        v = a["bufferView"]
        blocks[v] = raw
        views[v]["byteLength"] = len(raw)
        if target:
            views[v]["target"] = target
        a.update(componentType={"f":5126,"H":5123,"I":5125}[values.dtype.char],
                 count=len(values),type=kind)
        if bounds:
            a.update(min=values.min(axis=0).tolist(),max=values.max(axis=0).tolist())
        return index

    split = {}
    topology = hashlib.sha256()
    for name in ("LandingGear_Main_L","LandingGear_Main_R","NoseSlider",
                 "Fittings","Fittings_Hook","Fittings_StarterDoor"):
        node = next(n for n in nodes if n["name"]==name)
        mesh = doc["meshes"][node["mesh"]]
        primitives = mesh["primitives"]
        streams = [({k:array(doc,blob,i) for k,i in p["attributes"].items()},
                    array(doc,blob,p["indices"]).reshape(-1,3)) for p in primitives]
        tris = np.vstack([a["POSITION"][ids] for a,ids in streams])
        topology.update(tris.tobytes())
        tags,extra = select(name,tris)
        output = [[] for _ in range(1+len(extra))]
        for idx,(label,pivot) in enumerate(extra,1):
            nodes.append(dict(name=label,mesh=len(doc["meshes"]),translation=np.asarray(pivot).tolist()))
            node.setdefault("children",[]).append(len(nodes)-1)
            doc["meshes"].append(dict(name=label,primitives=output[idx]))
            split[label] = int((tags==idx).sum())
        offset = 0
        for p,(attributes,faces) in zip(primitives,streams):
            labels = tags[offset:offset+len(faces)]
            offset += len(faces)
            for part,j in enumerate(np.unique(labels)):
                chosen = faces[labels==j]
                ids,indices = np.unique(chosen,return_inverse=True)
                index = store(indices.ravel().astype(faces.dtype),"SCALAR",
                              None if part else p["indices"],34963)
                attr = {}
                for key,a in attributes.items():
                    values = a[ids]
                    if j and key=="POSITION":
                        values = (values-extra[j-1][1]).astype("<f4")
                    attr[key] = store(values,"VEC"+str(values.shape[1]),
                                      None if part else p["attributes"][key],34962,key=="POSITION")
                output[j].append(dict(attributes=attr,indices=index,material=p["material"]))
        assert all(output) and offset==len(tris)
        mesh["primitives"] = output[0]

    # The face groups above belong to this topology and ordering. A change
    # in unrelated seat tangents does not change those selections.
    assert topology.hexdigest()=="017beedb1cf8ecd264935d4d40c2362087ea99d0dfc28d781957d399abba1043"
    clip = dict(name="F-5E | Exterior inspection",channels=[],samplers=[])
    lookup = {n["name"]:i for i,n in enumerate(nodes)}
    clocks = {}
    for (name,key),(times,values) in sorted(tracks.items()):
        times = np.array(times,dtype="<f4").reshape(-1,1)
        values = np.array(values,dtype="<f4")
        sig = times.tobytes()
        if sig not in clocks:
            clocks[sig] = store(times,"SCALAR",bounds=True)
        index = store(values,"VEC4" if key=="rotation" else "VEC3")
        clip["channels"].append(dict(sampler=len(clip["samplers"]),target=dict(node=lookup[name],path=key)))
        clip["samplers"].append(dict(input=clocks[sig],output=index,interpolation="LINEAR"))
    doc["animations"] = [clip]
    payload = bytearray()
    for v,block in zip(views,blocks,strict=True):
        assert v["byteLength"]==len(block)
        v["byteOffset"] = len(payload)
        payload.extend(block)
        payload.extend(bytes(-len(payload)%4))
    doc["buffers"][0]["byteLength"] = len(payload)
    metadata = json.dumps(doc,separators=(",",":"),allow_nan=False).encode()
    metadata += b" "*(-len(metadata)%4)
    TARGET.write_bytes(struct.pack("<4sIII4s",b"glTF",2,len(metadata)+len(payload)+28,len(metadata),b"JSON")
                       +metadata+struct.pack("<I4s",len(payload),b"BIN\0")+payload)
    return split
