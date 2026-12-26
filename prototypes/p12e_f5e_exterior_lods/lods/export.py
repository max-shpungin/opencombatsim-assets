# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble the smaller meshes. No extensions, no embedded bitmaps or clips."""
import copy
from collections import defaultdict

from locality import optimize

import numpy as np

from geometry import (AIRCRAFT, BATCH, SHELL, TIRES, MODEL, append, det, face_cross,
                      transform, unique, unit, write_glb, digest, L0)


def pad(q, chip):
    # Develop each principal plane into a stable patch on the shared Lower sheet.
    # The pads are 166 px wide with generous gutters. Avoid addressing the edge
    # of a neighbouring metal or tint even on a diagonal.
    mid = np.array([140+192*(chip % 10), 2194+222*(chip // 10)])
    pos = q[:, :, :3]
    center = (pos.min((0, 1)) + pos.max((0, 1))) * .5
    span = np.maximum(np.ptp(pos, axis=(0, 1)), 1e-6)
    local = (pos-center)/span
    axis = np.abs(face_cross(q)).argmax(1)
    for k in range(3):
        sel = axis == k
        u = local[sel][:, :, [(k+1)%3, (k+2)%3]]
        q[sel, :, 6:8] = (mid + u * 82)/4096


def finish_chart(pc, m, g, q, level):
    # The reflector and fitting slots use the same BC pages, swizzles and
    # sampler. Retain the original tint and UV chart on both.
    if g == 9:
        return 3
    if level == 3:
        if g == 1 and pc.name == "Airframe":
            return 0  # mirror-equivalent side chart on this part only
        if g in (1, 2, 4, 5):
            chip = {1: 23, 2: 23, 4: 15, 5: 7}[g]
            if pc.name.startswith(("Wheel_", "BrakeRod", "NoseRam")):
                chip = 17
            elif pc.name.startswith(("Station_", "WingBox_", "LeadingEdge", "TrailingEdge", "Aileron")):
                chip = 23
            elif g == 5 and m == 14:
                chip = 3 if pc.name != "Airframe" else 64
            elif pc.name.startswith("MainWell") and g == 1:
                chip = 15
            elif pc.name.startswith(("BrakeWell", "Light_Bay", "NoseWell", "MainWell")):
                chip = 0
            pad(q, chip)
            return 3
    if g == 3 and ((q[:, :, 6:8].max() < .03) or
                   (pc.name.startswith("J85") and level >= 2)):
        pad(q, m)
    return g


def shading(q, stats):
    """Keep authored normals. Refit discontinuities at newly shortened bevels."""
    x = q[:, :, :3]
    raw = face_cross(q)
    assert (np.linalg.norm(raw, axis=1) > 1e-12).all()
    fn = unit(raw)
    n = unit(q[:, :, 3:6])
    back = np.sum(n*fn[:, None], axis=2) < .04
    stats["refitted_corners"] += int(back.sum())
    n[back] = np.broadcast_to(fn[:, None], n.shape)[back]
    if q.shape[2] > 8:
        alt = unit(q[:, :, 3:6] + q[:, :, 11:14])
        free = unit(face_cross(x + q[:, :, 8:11]))
        refit = np.sum(alt*free[:, None], axis=2) < .04
        alt[refit] = np.broadcast_to(free[:, None], alt.shape)[refit]
        q[:, :, 11:14] = alt-n
    q[:, :, 3:6] = n
    # A tiny triangle entirely within a material island may collapse to a
    # line in UV space. Restore a local derivative within a texel or two.
    bad = abs(det(q.astype("f").astype("d"))) < 1.e-12
    if bad.any():
        uv = q[:, :, 6:8]
        mid = np.clip(uv[bad].mean(axis=1, keepdims=True), .0006, .9994)
        uv[bad] = mid + np.array([[-1., -.7], [1., -.7], [0., 1.]])/4096
        stats["repaired_uv"] += int(bad.sum())
    assert np.all((q[:, :, 6:8] >= -1e-6) & (q[:, :, 6:8] <= 1.000001))


def indexed(q, joints):
    """Orthonormal angle-weighted tangent frame, split on UV chirality or joint."""
    # All derivatives are evaluated on the final serialized values.
    # Flush numerical dust on orthogonal axes before indexing. These values
    # can otherwise differ between Blender and standalone linear algebra.
    q[abs(q) < 1.e-12] = 0.
    q = q.astype("<f4").astype(float)
    a, b, c = q.transpose(1, 0, 2)
    u, v = b-a, c-a
    hand = np.sign(det(q))
    assert hand.all()
    tangent = unit((u[:, :3]*v[:, 7:8]-v[:, :3]*u[:, 7:8])*hand[:, None])
    bitangent = unit((v[:, :3]*u[:, 6:7]-u[:, :3]*v[:, 6:7])*hand[:, None])
    n = q[:, :, 3:6]
    w = np.where(np.sum(np.cross(n, tangent[:, None])*bitangent[:, None], axis=2) < 0, -1., 1.)
    extra = np.broadcast_to(joints[:, None], w.shape)
    merged = np.concatenate([q, w[:, :, None], extra[:, :, None]], axis=2).astype("f")
    merged[merged == 0] = 0  # signed zeros are one vertex
    vertex, ids = unique(merged)
    p = q[:, :, :3]
    l, r = np.roll(p, 1, axis=1)-p, np.roll(p, -1, axis=1)-p
    angles = np.arctan2(np.linalg.norm(np.cross(l, r), axis=2), (l*r).sum(2))
    result = np.zeros((len(vertex), 3))
    np.add.at(result, ids.ravel(), (angles[:, :, None]*tangent[:, None]).reshape(-1, 3))
    n = vertex[:, 3:6].astype(float)
    result -= n*(n*result).sum(1, keepdims=True)
    small = np.linalg.norm(result, axis=1) < 1e-7
    result[small] = np.cross(n[small], np.eye(3)[abs(n[small]).argmin(1)])
    return vertex[:, :-2], ids, np.column_stack((unit(result), vertex[:, -2])), vertex[:, -1].astype(int)


def export(path, level, air, pieces, tangents=False):
    doc = copy.deepcopy(air.doc)
    names = air.names
    by_name = dict(zip(names, doc["nodes"]))
    doc["asset"]["extras"].update(lod=level, sourceLOD0=digest(L0))
    doc["asset"]["generator"] = doc["asset"]["generator"].replace("LOD0", f"LOD{level}")
    doc.update(accessors=[], bufferViews=[], meshes=[])
    for n in by_name.values():
        n.pop("mesh", None)
    b = bytearray()
    stats = dict(level=level, triangles=0, draws=0, vertices=0, repaired_uv=0, refitted_corners=0,
                 opaque_fifo_misses_12_16_32=[[0, 0] for _ in range(3)])
    rigid_weights = []
    sk, = doc["skins"]
    joints = [names[i] for i in sk["joints"]]
    for name in sorted(pieces):
        pc = pieces[name]
        if pc.driver in TIRES or pc.driver.startswith("Station_"):
            continue
        owner = pc.driver
        while owner not in joints:
            joints.append(owner)
            owner = air.parent[owner]
    assert len(joints) <= 255
    sk["joints"] = [names.index(n) for n in joints]
    bind = np.stack([np.linalg.inv(air.rest[n]).T.flatten() for n in joints])
    bind[bind == 0] = 0.  # Canonicalize the sign of zero after inversion.
    sk["inverseBindMatrices"] = append(doc, b, bind)
    stats["joints"] = len(joints)
    groups = defaultdict(list)
    for name, pc in sorted(pieces.items()):
        # The seven pylons have zero travel. Keep each complete attachment
        # hierarchy for ISM stores while batching the pylon with the fixed hull.
        driver = AIRCRAFT if pc.driver.startswith("Station_") else pc.driver
        for mat, finish in sorted(set(zip(pc.mat.tolist(), pc.finish.tolist()))):
            q = pc.tri[(pc.mat == mat) & (pc.finish == finish)].copy()
            material = finish_chart(pc, finish, mat, q, level)
            node = BATCH
            if driver in TIRES:
                node = driver
                q[:, :, :3] = transform(q[:, :, :3], np.linalg.inv(air.rest[driver]))
                assert np.allclose(air.rest[driver][:3, :3], np.eye(3))
            elif driver == AIRCRAFT and (level == 1 or level == 2 and material in (0, 1, 3, 5, 6, 8)
                                        or level == 3 and material == 6):
                node = SHELL
            shading(q, stats)
            groups[node, material].append((q, [names.index(name), finish, len(q), names.index(driver)]))
    for node in (SHELL, BATCH, *TIRES):
        mesh = {"name": node + "_Mesh", "primitives": []}
        by_name[node]["mesh"] = len(doc["meshes"])
        doc["meshes"].append(mesh)
        for (owner, material), data in sorted(groups.items()):
            if owner != node:
                continue
            arrays, info = zip(*data)
            q = np.concatenate(arrays)
            bones = (np.repeat([joints.index(names[c]) for i, f, count, c in info],
                               [r[2] for r in info]) if node == BATCH else np.zeros(len(q), np.uint8))
            verts, ids, tangent, joint_id = indexed(q, bones)
            if doc["materials"][material].get("alphaMode") != "BLEND":
                verts, ids, tangent, joint_id = optimize(verts, ids, tangent, joint_id, info,
                                                          stats["opaque_fifo_misses_12_16_32"])
            assert len(verts) < 65535
            attrs = dict(POSITION=append(doc, b, verts[:, :3], bounds=True),
                         NORMAL=append(doc, b, verts[:, 3:6]),
                         TEXCOORD_0=append(doc, b, verts[:, 6:8]))
            if tangents:
                attrs["TANGENT"] = append(doc, b, tangent)
            if node == BATCH:
                v = np.zeros((len(verts), 4), np.uint8)
                v[:, 0] = joint_id
                attrs["JOINTS_0"] = append(doc, b, v, 5121)
                rigid_weights.append((attrs, len(v)))
            prim = dict(attributes=attrs, material=material, indices=append(doc, b, ids.ravel(), 5123),
                        extras=dict(rigidRanges=list(info)))
            if node in TIRES:
                mesh.update(weights=[0.0], extras=dict(targetNames=["Airborne"]))
                prim["targets"] = [dict(POSITION=append(doc, b, verts[:, 8:11], bounds=True),
                                        NORMAL=append(doc, b, verts[:, 11:14]))]
            mesh["primitives"].append(prim)
            stats["triangles"] += len(q)
            stats["vertices"] += len(verts)
            stats["draws"] += 1
        assert mesh["primitives"]
    # The single joint index differs from part to part. The rigid weight is
    # always exactly (1,0,0,0), so one buffer view with a packed, explicit
    # 4-byte stride serves every count. Positions and UVs remain float32.
    v = np.zeros((max(count for _, count in rigid_weights), 4), np.uint8)
    v[:, 0] = 255
    index = append(doc, b, v, 5121, normalized=True)
    doc["bufferViews"][-1]["byteStride"] = 4
    for attrs, count in rigid_weights:
        if count == len(v):
            attrs["WEIGHTS_0"] = index
        else:
            attrs["WEIGHTS_0"] = len(doc["accessors"])
            doc["accessors"].append(dict(doc["accessors"][index], count=count))
    stats["weight_bytes_saved"] = 4 * (sum(n for _, n in rigid_weights) - len(v))
    write_glb(path, doc, b)
    stats.update(bytes=path.stat().st_size, sha256=digest(path))
    return stats
