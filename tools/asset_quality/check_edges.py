# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Find unintended normal splits on adjacent, nearly coplanar opaque faces.

Work in the parked GLB frame. These are leads to check against the authored
surface and Unreal. Never weld separately moving or deliberately hard parts.
"""
import numpy as np


def angles(left, right):
    # atan2 is stable when a pair is almost parallel.
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(left, right), axis=1),
                                 (left*right).sum(axis=1)))


def survey(vertices, triangles, normals, owners):
    """Scene millimetres and normalized glTF corner normals, before rendering."""
    if (vertices.ndim != 2 or vertices.shape[1] != 3 or normals.shape != vertices.shape
            or triangles.shape != (len(owners), 3) or not len(triangles)
            or not np.issubdtype(triangles.dtype, np.integer) or triangles.min() < 0
            or triangles.max() >= len(vertices) or not np.isfinite(vertices).all()
            or not np.isfinite(normals).all() or np.any(np.linalg.norm(normals, axis=1) < 1e-8)):
        raise ValueError("Invalid geometry for edge-normal survey")

    # Match chart copies by position, while retaining distinct corner indices.
    _, welded = np.unique(vertices.round(3), axis=0, return_inverse=True)
    welded = welded.ravel().astype(np.int64)
    a = triangles.ravel()
    b = triangles[:, [1, 2, 0]].ravel()
    forward = welded[a] < welded[b]
    lo, hi = np.where(forward, a, b), np.where(forward, b, a)
    code = welded[lo]*len(vertices) + welded[hi]
    order = np.argsort(code, kind="stable")
    first = np.flatnonzero(np.r_[True, np.diff(code[order]) != 0])
    pair = first[np.diff(np.r_[first, len(order)]) == 2]
    f, g = order[pair], order[pair+1]
    split = ((forward[f] != forward[g]) & (welded[lo[f]] != welded[hi[f]])
             & ((lo[f] != lo[g]) | (hi[f] != hi[g])))
    f, g = f[split], g[split]
    same = np.fromiter((owners[i][:3] == owners[j][:3] for i, j in zip(f//3, g//3)), dtype=bool)
    f, g = f[same], g[same]
    xyz = vertices[triangles]
    face = np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0])
    valid = np.linalg.norm(face, axis=1) > 1e-4
    fold = angles(face[f//3], face[g//3])
    near = valid[f//3] & valid[g//3] & (fold <= 3.)
    f, g, fold = f[near], g[near], fold[near]
    jump_a = angles(normals[lo[f]], normals[lo[g]])
    jump_b = angles(normals[hi[f]], normals[hi[g]])

    def points(selection):
        leads = []
        for i in np.flatnonzero(selection):
            left, right = owners[f[i]//3], owners[g[i]//3]
            ends = vertices[[lo[f[i]], hi[f[i]]]]
            leads.append(dict(node=left[0], node_index=left[1], primitive=left[2],
                              triangles=[left[3], right[3]], midpoint_mm=ends.mean(0).round(4).tolist(),
                              length_mm=round(float(np.linalg.norm(ends[1]-ends[0])), 4),
                              fold_degrees=round(float(fold[i]), 4),
                              jumps_degrees=[round(float(j[i]), 4) for j in (jump_a, jump_b)]))
        return leads

    # A single bad corner may be the termination of a chamfer or a split
    # around a rivet. Retain these for inspection separately from full steps.
    both = np.minimum(jump_a, jump_b) > 8.
    one = (fold <= .25) & (np.maximum(jump_a, jump_b) > 8.) & ~both
    suspects = points(both)
    return dict(tested=len(f), flags=len(suspects), suspects=suspects, isolated_corners=points(one))
