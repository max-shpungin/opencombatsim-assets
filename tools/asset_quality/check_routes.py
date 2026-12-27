# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only diagnostic for explicitly registered interfaces on a rigid GLB.

Use inspect_registered from regular Python. Only this trusted file runs in
Blender. The task supplies numbers and names, never executable checks.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proto"))
from rigid_skin import _rows
from verify_exterior import parse_glb


def inspect_registered(model, register):
    proc = subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec",
                           "--python-exit-code", "2", "-P", str(Path(__file__).resolve()),
                           "--", str(model.resolve()), str(register.resolve())],
                          capture_output=True, text=True, errors="replace", timeout=120)
    rows = [s for s in proc.stdout.splitlines() if s.startswith("OCS_ROUTES ")]
    if proc.returncode or len(rows) != 1:
        raise ValueError("Route registration failed. Review landmarks. " +
                         (proc.stdout + proc.stderr)[-1000:])
    result = json.loads(rows[0].split(" ", 1)[1])
    for name, path in (("glb_sha256", model), ("register_sha256", register)):
        if result[name] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError("Route inputs changed during inspection")
    return result


def islands(vertices, triangles):
    # Rejoin chart and normal splits at micron precision in mesh-local mm.
    # Run the actual intersections on original unrounded positions.
    unique, remap = np.unique(vertices.round(3), return_inverse=True, axis=0)
    welded = remap.reshape(-1)[triangles]
    parent = np.arange(len(unique))
    for _ in range(128):
        before = parent.copy()
        labels = parent[welded].min(axis=1)
        np.minimum.at(parent, welded.ravel(), np.repeat(labels, 3))
        parent = parent[parent]
        if np.array_equal(before, parent):
            return unique, parent, parent[welded[:, 0]]
    raise ValueError("Connectivity did not converge")


def identify(unique, parent, landmarks):
    parts = {}
    for name, (x, y, z, radius) in landmarks.items():
        if not 0 < radius < float("inf"):
            raise ValueError("Invalid landmark radius")
        found = np.unique(parent[np.linalg.norm(unique - [x, y, z], axis=1) < radius])
        if len(found) != 1 or found[0] in parts.values():
            raise ValueError(f"Missing, ambiguous or shared landmark {name}")
        parts[name] = found[0]
    return parts


def terminal(points, end):
    """Require a registered flat end, including the actual rim, in mm."""
    center = np.asarray(end["center_mm"], dtype=float)
    axis = np.asarray(end["axis"], dtype=float)
    radius = float(end["radius_mm"])
    if (center.shape != (3,) or axis.shape != (3,) or not np.isfinite(center).all()
            or not np.isclose(np.linalg.norm(axis), 1) or not 0 < radius < float("inf")):
        raise ValueError("Invalid end registration")
    delta = points - center
    ring = points[(np.abs(delta @ axis) < .002) &
                  (np.abs(np.linalg.norm(delta, axis=1) - radius) < .002)]
    if (len(ring) < 3 or len(ring) != end["rim_count"]
            or np.linalg.norm(ring.mean(axis=0) - center) > .002
            or np.max(delta @ axis) > .002):
        raise ValueError(f"Re-register terminal {end['part']}")
    return np.vstack((ring.mean(axis=0), ring))


def edge_witness(vertices, triangles, faces, targets, other):
    # Overlap alone can miss a perpendicular cut when an unrelated vertex
    # lies exactly in the cutting plane. Cast the finite edge segments too.
    from mathutils import Vector
    seen = set()
    for face in faces:
        a, b, c = triangles[face]
        for i, j in ((a, b), (b, c), (c, a)):
            key = (min(i, j), max(i, j))
            if key in seen:
                continue
            seen.add(key)
            delta = Vector(vertices[j] - vertices[i])
            if delta.length == 0:
                raise ValueError("Zero-length edge in route")
            hit = other.ray_cast(Vector(vertices[i]), delta, delta.length)[2]
            if hit is not None:
                return int(face), int(targets[hit])
    return None


def measure(vertices, triangles, group):
    from mathutils.bvhtree import BVHTree
    unique, parent, owners = islands(vertices, triangles)
    parts = identify(unique, parent, group["landmarks_mm"])
    checks, trees = [], {}
    def tree(name):
        if name not in trees:
            faces = np.flatnonzero(owners == parts[name])
            used, ix = np.unique(triangles[faces], return_inverse=True)
            trees[name] = faces, BVHTree.FromPolygons(vertices[used].tolist(),
                                                       ix.reshape(-1, 3).tolist(), all_triangles=True)
        return trees[name]

    for a, b in group["separate"]:
        if a == b:
            raise ValueError("Need distinct parts for clearance")
        ia, left = tree(a)
        ib, right = tree(b)
        pairs = left.overlap(right)
        witness = min((int(ia[i]), int(ib[j])) for i, j in pairs) if pairs else None
        if witness is None:
            witness = edge_witness(vertices, triangles, ia, ib, right)
        if witness is None:
            reverse = edge_witness(vertices, triangles, ib, ia, left)
            witness = reverse[::-1] if reverse else None
        checks.append(dict(parts=[a, b], overlap_pairs=len(pairs), faces=witness, flag=witness is not None))
    for end in group["ends"]:
        a, b = end["part"], end["seat"]
        limit = float(end["max_gap_mm"])
        if a == b or not 0 <= limit < float("inf"):
            raise ValueError("Invalid seat or gap")
        samples = terminal(unique[parent == parts[a]], end)
        seat = tree(b)[1]
        gaps = [seat.find_nearest(p.tolist())[3] for p in samples]
        checks.append(dict(parts=[a, b], center_mm=round(gaps[0], 4), worst_rim_mm=round(max(gaps[1:]), 4),
                           limit_mm=limit, flag=max(gaps) > limit))
    if not checks or len({tuple(c["parts"]) for c in checks}) != len(checks):
        raise ValueError("Missing or duplicate interface checks")
    return checks


def inspect(model, register):
    config = json.loads(register.read_bytes())
    if config["schema"] != "ocs.routes.v1" or not config["groups"]:
        raise ValueError("Expected groups of rigid interfaces")
    doc, blob = parse_glb(model)
    checks = []
    for group in config["groups"]:
        mesh, = [m for m in doc["meshes"] if m.get("name") == group["mesh"]]
        prim, = [p for p in mesh["primitives"] if p.get("material") == group["material"]]
        if prim.get("mode", 4) != 4 or prim.get("targets") or "JOINTS_0" in prim["attributes"]:
            raise ValueError("Only rigid triangle lists supported")
        positions = prim["attributes"]["POSITION"]
        v = np.asarray(list(_rows(doc, blob, positions, "VEC3", (5126,))[1])) * 1000
        f = np.asarray(list(_rows(doc, blob, prim["indices"], "SCALAR", (5121, 5123, 5125))[1])).reshape(-1, 3)
        if not np.isfinite(v).all() or not f.size or f.max() >= len(v):
            raise ValueError("Invalid registered geometry")
        results = measure(v, f, group)
        checks.extend(dict(mesh=group["mesh"], material=group["material"], **r) for r in results)
    if len(checks) != config["expected_checks"]:
        raise ValueError("Incomplete route coverage")
    return dict(glb_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                register_sha256=hashlib.sha256(register.read_bytes()).hexdigest(),
                flags=sum(c["flag"] for c in checks), checks=checks)


if __name__ == "__main__":
    paths = [Path(s) for s in sys.argv[sys.argv.index("--")+1:]]
    print("OCS_ROUTES " + json.dumps(inspect(*paths)))
