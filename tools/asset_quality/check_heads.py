# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Find possible unsupported short round heads in a parked opaque glTF assembly.

This is geometric triage. Prove each suspect and its siblings against the
intended support, and check both faces in the engine. No approval is implied.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "proto")]
from check_routes import islands


def inspect(model, include_edges=False):
    extra = ["--edge-normals"] if include_edges else []
    result = subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec",
                             "--python-exit-code", "2", "-P", str(HERE), "--", str(model.resolve()), *extra],
                            capture_output=True, text=True, errors="replace", timeout=180)
    rows = [s for s in result.stdout.splitlines() if s.startswith("OCS_HEADS ")]
    if result.returncode or len(rows) != 1:
        raise ValueError("Inconclusive fastener sweep. " + (result.stdout + result.stderr)[-1000:])
    report = json.loads(rows[0].split(" ", 1)[1])
    if report["glb_sha256"] != hashlib.sha256(model.read_bytes()).hexdigest():
        raise ValueError("Model changed during fastener sweep")
    return report


def profile(points):
    """Two parallel flat rings of equal radius, at least five sides, in mm."""
    if len(points) < 10 or len(points) % 2:
        return None
    delta = points - points.mean(axis=0)
    _, scales, axes = np.linalg.svd(delta, full_matrices=False)
    if scales[0] < .01 or scales[1] < .985*scales[0] or scales[2] > .92*scales[1]:
        return None
    axis = axes[-1]
    along = delta @ axis
    depth = float(np.ptp(along))
    radii = np.linalg.norm(delta - np.outer(along, axis), axis=1)
    radius = float(radii.mean())
    if (not 1 < radius < 40 or not .2 <= depth <= 1.30*radius
            or np.max(abs(radii-radius)) > .01):
        return None
    rings = np.split(points[np.argsort(along)], 2)
    if any(np.ptp(ring @ axis) > .01 for ring in rings):
        return None
    return axis, depth, radius, rings


def classify(gaps, reverse, radius, touching):
    # A recessed pin may engage the centre while the whole rim overhangs.
    # A transverse mount may carry a head with daylight on both faces.
    if (reverse[0] is not None or None in gaps or gaps[0] <= .05 or max(gaps) > radius
            or sum(v > .05 for v in gaps[1:]) <= (len(gaps)-1)/2):
        return None
    if not touching and min(gaps) > .05:
        return "detached"
    if min(gaps) < -.05:
        return "partial"
    return None


def sweep(vertices, triangles, owners, *, include_sleeves=False):
    from mathutils.bvhtree import BVHTree

    def tree(faces):
        used, index = np.unique(triangles[faces], return_inverse=True)
        return BVHTree.FromPolygons(vertices[used].tolist(),
                                    index.reshape(-1, 3).tolist(), all_triangles=True)

    unique, parent, labels = islands(vertices, triangles)
    low, high = vertices[triangles].min(axis=1), vertices[triangles].max(axis=1)
    groups, counts = np.unique(labels, return_counts=True)
    tested = Counter()
    suspects = []
    for label in groups[(counts >= 12) & (counts <= 260)]:
        points = unique[parent == label]
        shape = profile(points)
        if shape is None:
            continue
        axis, depth, radius, rings = shape
        indices = np.flatnonzero(labels == label)
        name, node, primitive, face = owners[indices[0]]
        tested[name] += 1
        # Use triangle bounds, not vertex proximity. A large skin triangle
        # covering the seat may have all three vertices far from the head.
        near = np.flatnonzero((labels != label) & (low < points.max(0)+2*radius).all(1)
                              & (high > points.min(0)-2*radius).all(1))
        if not len(near):
            continue
        other = tree(near)
        readings = []
        for sign, ring in zip((-1, 1), rings):
            inward = sign*axis
            gaps, hits = [], []
            for pt in np.vstack((ring.mean(axis=0), ring)):
                # Start just inside the opposite face. A hidden pin
                # entering a hollow cap must register as engagement.
                start = depth - .01
                _, _, i, distance = other.ray_cast((pt-start*inward).tolist(), inward.tolist(),
                                                    start+2*radius)
                gaps.append(None if i is None else round(float(distance)-start, 4))
                hits.append(None if i is None else int(near[i]))
            readings.append((gaps, hits))
        for side, (gaps, hits) in enumerate(readings):
            if gaps[0] is None or gaps[0] <= .05:
                continue
            contact = bool(tree(indices).overlap(other))
            kind = classify(gaps, readings[1-side][0], radius, contact)
            if kind:
                suspects.append(dict(kind=kind, node=name, node_index=node, primitive=primitive,
                                     triangle=face, center_mm=points.mean(axis=0).round(4).tolist(),
                                     depth_mm=round(depth, 4), radius_mm=round(radius, 4),
                                     center_and_rim_mm=gaps, opaque_target_faces=hits,
                                     touching=contact))
    result = dict(tested=sum(tested.values()), by_node=dict(tested), flags=len(suspects),
                  suspects=suspects)
    if include_sleeves:
        import check_sleeves
        result["sleeves"] = check_sleeves.survey(vertices, triangles, owners, labels)
    return result


if __name__ == "__main__":
    from scan_exterior_contacts import geometry, parse_glb
    model = Path(sys.argv[sys.argv.index("--")+1])
    source = hashlib.sha256(model.read_bytes()).hexdigest()
    v, f, normals, owners = geometry(*parse_glb(model))
    geometry_report = sweep(v*1000, f, owners, include_sleeves=True)
    if "--edge-normals" in sys.argv[sys.argv.index("--")+2:]:
        import check_edges
        geometry_report["edges"] = check_edges.survey(v*1000, f, normals, owners)
    print("OCS_HEADS " + json.dumps(dict(glb_sha256=source, **geometry_report)))
