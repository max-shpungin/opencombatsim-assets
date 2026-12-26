# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""GLB subset used by the approved aircraft. Lengths in m, axes right / up / aft."""
import json
import math
import struct
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from approved import APPROVED, MODEL, STAGE, TASK, check_files, digest, verified_source

WORK = STAGE.parent
ROOT = TASK.parents[1]
sys.path.insert(0, str(TASK / "_renders/deps"))
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
DIMS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
AIRCRAFT = "F5E_1986"
BATCH = "Batch_joint"
SHELL = "Shell_fixed"
TIRES = ("Carcass_Main_L", "Carcass_Main_R", "Carcass_Nose")
PARTS = ("POSITION", "NORMAL", "TEXCOORD_0")
L0 = APPROVED / MODEL
GAUGES = WORK / "Gauges.glb"
REVIEW = json.loads((APPROVED / "APPROVAL.json").read_bytes())["reviewed_inspection"]
CLIP = TASK / REVIEW["task_relative_path"]
if not CLIP.is_file():
    from testdata import DATA as CLIP


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def product(level, dest=STAGE):
    return dest / MODEL.replace("lod0", f"lod{level}")


def load_glb(path):
    data = path.read_bytes()
    magic, ver, size, n, tag = struct.unpack_from("<4sIII4s", data)
    assert (magic, ver, size, tag) == (b"glTF", 2, len(data), b"JSON")
    length, tag = struct.unpack_from("<I4s", data, n + 20)
    assert tag == b"BIN\0" and n + length + 28 == size
    return json.loads(data[20:20+n]), memoryview(data)[28+n:]


def write_glb(path, doc, b):
    doc["buffers"] = [{"byteLength": len(b)}]
    js = json.dumps(doc, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode()
    js += b" " * (-len(js) % 4)
    b += b"\0" * (-len(b) % 4)
    with path.open("wb") as f:
        f.write(struct.pack("<4sIII4s", b"glTF", 2, 28+len(js)+len(b), len(js), b"JSON"))
        f.write(js)
        f.write(struct.pack("<I4s", len(b), b"BIN\0"))
        f.write(b)


def append(doc, b, values, ctype=5126, normalized=False, bounds=False):
    values = np.ascontiguousarray(values, dtype=TYPES[ctype])
    dim = 1 if values.ndim == 1 else values.shape[1]
    assert values.ndim in (1, 2) and len(values) and np.isfinite(values).all()
    b += b"\0" * (-len(b) % 4)
    item = dict(bufferView=len(doc["bufferViews"]), componentType=ctype, count=len(values),
                type=next(k for k, v in DIMS.items() if v == dim))
    if bounds:
        item.update(min=values.min(0).tolist(), max=values.max(0).tolist())
    if normalized:
        item["normalized"] = True
    doc["bufferViews"].append(dict(buffer=0, byteOffset=len(b), byteLength=values.nbytes))
    b.extend(values.tobytes())
    doc["accessors"].append(item)
    return len(doc["accessors"]) - 1


def unit(a):
    return a / np.maximum(1e-30, np.linalg.norm(a, axis=-1, keepdims=True))


def face_cross(x):
    return np.cross(x[:, 1, :3] - x[:, 0, :3], x[:, 2, :3] - x[:, 0, :3])


def det(x):
    a, b = (x[:, 1:, 6:8] - x[:, :1, 6:8]).transpose(1, 0, 2)
    return a[:, 0]*b[:, 1] - b[:, 0]*a[:, 1]


def transform(x, mat):
    return x @ mat[:3, :3].T + mat[:3, 3]


def unique(x):
    """Index by actual stored rows. Keep first-use order for vertex fetch."""
    a = np.ascontiguousarray(x.reshape(-1, x.shape[-1]))
    _, idx, inv = np.unique(a.view(f"V{a.strides[0]}"), return_index=True, return_inverse=True)
    order = idx.argsort()
    return a[idx[order]], order.argsort()[inv.reshape(x.shape[:-1])].astype(np.int32)


def rotation(q):
    x, y, z, w = q
    s = 2.0 / (x*x + y*y + z*z + w*w)
    return np.array([[1-s*(y*y+z*z), s*(x*y-z*w), s*(x*z+y*w)],
                     [s*(x*y+z*w), 1-s*(x*x+z*z), s*(y*z-x*w)],
                     [s*(x*z-y*w), s*(y*z+x*w), 1-s*(x*x+y*y)]])


@dataclass
class Part:
    name: str
    driver: str
    tri: np.ndarray   # 3 corners, each with position, normal, UV, optional tire deltas
    finish: np.ndarray
    mat: np.ndarray

    def select(self, sel):
        return Part(self.name, self.driver, self.tri[sel], self.finish[sel], self.mat[sel])

    @property
    def xyz(self):
        return self.tri[:, :, :3]

    def __len__(self):
        return len(self.tri)


class File:
    def __init__(self, path):
        self.path = path
        self.doc, self.bin = load_glb(path)
        self.nodes = {n["name"]: n for n in self.doc["nodes"]}
        self.names = list(self.nodes)
        assert len(self.names) == len(self.doc["nodes"])
        self.parent = {self.names[i]: k for k, n in self.nodes.items() for i in n.get("children", [])}
        self.rest = self.world({})

    def arr(self, i):
        a = self.doc["accessors"][i]
        v = self.doc["bufferViews"][a["bufferView"]]
        dtype, width = TYPES[a["componentType"]], DIMS[a["type"]]
        assert "sparse" not in a
        if "byteStride" in v:
            assert v["byteStride"] == np.dtype(dtype).itemsize * width
        x = np.frombuffer(self.bin, dtype, a["count"] * width,
                          v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, width)
        if a.get("normalized"):
            x = x.astype(float) / np.iinfo(x.dtype).max
        return x

    def world(self, pose):
        world = {}

        def place(name):
            if name not in world:
                n = self.nodes[name]
                assert "matrix" not in n
                def get(key, base):
                    return pose.get((name, key), n.get(key, base))
                m = np.eye(4)
                m[:3, 3] = get("translation", [0, 0, 0])
                m[:3, :3] = rotation(get("rotation", [0, 0, 0, 1])) * get("scale", [1, 1, 1])
                world[name] = place(self.parent[name]) @ m if name in self.parent else m
            return world[name]
        for name in self.nodes:
            place(name)
        return world

    def parts(self, *, local=False):
        """Read stored mesh values and check the full rigid weight association.

        For motion checks use the serialized inverse bind matrices, including
        float rounding, instead of reconstructing them from the rest nodes.
        """
        data = defaultdict(list)
        owners = {}
        for name, n in self.nodes.items():
            if "mesh" not in n:
                continue
            if "skin" in n:
                skin = self.doc["skins"][n["skin"]]
                joints = [self.names[t] for t in skin["joints"]]
                bind = self.arr(skin["inverseBindMatrices"]).astype(float).reshape(-1, 4, 4).transpose(0, 2, 1)
                for j, key in enumerate(joints):
                    assert np.max(abs(self.rest[key] @ bind[j] - np.eye(4))) < 2e-6, key
            for prim in self.doc["meshes"][n["mesh"]]["primitives"]:
                att = prim["attributes"]
                ix = self.arr(prim["indices"]).reshape(-1, 3)
                x = np.hstack([self.arr(att[k]) for k in PARTS]).astype(float)
                if "targets" in prim:
                    assert name in TIRES
                    x = np.hstack([x, *(self.arr(prim["targets"][0][k]) for k in PARTS[:2])])
                if "skin" in n:
                    ji = self.arr(att["JOINTS_0"])[:, 0]
                    assert (self.arr(att["WEIGHTS_0"]) == [1, 0, 0, 0]).all()
                elif not local:
                    x[:, :3] = transform(x[:, :3], self.rest[name])
                    x[:, 3:6] = x[:, 3:6] @ self.rest[name][:3, :3].T
                start = 0
                for k, finish, count, c in prim["extras"]["rigidRanges"]:
                    who, owner = self.names[k], self.names[c]
                    assert owners.setdefault(who, owner) == owner
                    f = ix[start:start+count]
                    if "skin" in n:
                        assert (ji[f] == joints.index(owner)).all(), who
                    else:
                        assert owner == name or name == SHELL and owner == AIRCRAFT, who
                    values = x[f]
                    if local and "skin" in n:
                        bone = bind[joints.index(owner)]
                        values[:, :, :3] = transform(values[:, :, :3], bone)
                        values[:, :, 3:6] = values[:, :, 3:6] @ bone[:3, :3].T
                    data[who].append((values, finish, prim["material"]))
                    start += count
                assert start == len(ix)
        return {k: Part(k, owners[k], np.concatenate([r[0] for r in rows]),
                        *(np.concatenate([np.full(len(r[0]), r[i], np.int32) for r in rows])
                          for i in (1, 2))) for k, rows in data.items()}


def components(part):
    """Weld positions across chart cuts only for topological operations."""
    pts, f = unique(np.rint(part.xyz * 1e6).astype(np.int32))
    parent = list(range(len(pts)))

    def head(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in f.tolist():
        u, v, w = head(a), head(b), head(c)
        parent[u] = parent[v] = parent[w] = min(u, v, w)
    bucket = defaultdict(list)
    for i, v in enumerate(f[:, 0].tolist()):
        bucket[head(v)].append(i)
    return [np.asarray(bucket[k], int) for k in sorted(bucket)]


def master():
    hashes, _ = verified_source()
    check_files(STAGE, hashes)
    return File(L0)
