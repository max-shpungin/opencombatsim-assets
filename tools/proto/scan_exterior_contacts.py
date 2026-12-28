# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inspect the actual parked GLB. Run headlessly in Blender, never save a scene.

Coordinates are glTF scene metres (right, up, aft). A hit is an investigation
point, not a claim that a particular overlap is incorrect. Use the unmodified
index stream so a witness maps back to a primitive and source triangle.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rigid_skin import _rows, _primitive_joints, _scene_roots
from verify_exterior import parse_glb


def transforms(doc):
    nodes = doc["nodes"]
    roots = doc["scenes"][doc.get("scene", 0)]["nodes"]
    _scene_roots(nodes, roots)
    pending = [(i, Matrix.Identity(4)) for i in roots]
    world = {}
    while pending:
        i, parent = pending.pop()
        node = nodes[i]
        if "matrix" in node:
            local = Matrix(np.array(node["matrix"]).reshape(4, 4).T.tolist())
        else:
            x, y, z, w = node.get("rotation", [0, 0, 0, 1])
            local = Matrix.LocRotScale(Vector(node.get("translation", [0]*3)),
                                       Quaternion((w, x, y, z)), Vector(node.get("scale", [1]*3)))
        world[i] = parent @ local
        pending.extend((k, world[i]) for k in node.get("children", []))
    return world


def geometry(doc, blob):
    # Resolve instancing and rigid batches in the same frame, across materials.
    world = transforms(doc)
    points, faces, normals, owners = [], [], [], []
    for i, matrix in world.items():
        node = doc["nodes"][i]
        if "mesh" not in node:
            continue
        if "EXT_mesh_gpu_instancing" in node.get("extensions", {}):
            raise ValueError("Expand GPU instances for the construction scan")
        skin = doc["skins"][node["skin"]] if "skin" in node else None
        if skin:
            joints = skin["joints"]
            bind = [Matrix.Identity(4)] * len(joints)
            if "inverseBindMatrices" in skin:
                _, rows = _rows(doc, blob, skin["inverseBindMatrices"], "MAT4", (5126,))
                bind = [Matrix(np.array(r).reshape(4, 4).T.tolist()) for r in rows]
        for j, p in enumerate(doc["meshes"][node["mesh"]]["primitives"]):
            mat = doc["materials"][p["material"]] if "material" in p else {}
            if mat.get("alphaMode", "OPAQUE") != "OPAQUE":
                continue
            if p.get("mode", 4) != 4 or p.get("targets") or p.get("extensions", {}).get("KHR_draco_mesh_compression"):
                raise ValueError("Need uncompressed rigid triangle primitives")
            attrs = p["attributes"]
            def vectors(attr):
                return np.array(list(_rows(doc, blob, attrs[attr], "VEC3", (5126,))[1]))
            pos, norm = vectors("POSITION"), vectors("NORMAL")
            if len(pos) != len(norm):
                raise ValueError("Normal count differs from position count")
            indices = (np.array(list(_rows(doc, blob, p["indices"], "SCALAR", (5121, 5123, 5125))[1]))
                       if "indices" in p else np.arange(len(pos)))
            tris = indices.reshape(-1, 3)
            slots = np.full(len(pos), i)
            matrices = {i: matrix}
            if skin:
                _primitive_joints(doc, blob, p, joints)
                values = list(_rows(doc, blob, attrs["JOINTS_0"], "VEC4", (5121, 5123))[1])
                weights = list(_rows(doc, blob, attrs["WEIGHTS_0"], "VEC4", (5121, 5123, 5126), weights=True)[1])
                slots = np.array([joints[v[np.argmax(w)]] for v, w in zip(values, weights, strict=True)])
                matrices = {joint: world[joint] @ bind[k] for k, joint in enumerate(joints)}
                if np.any(slots[tris] != slots[tris[:, :1]]):
                    raise ValueError("Triangle spans multiple joints")
            for joint in np.unique(slots):
                use = slots == joint
                transform = np.asarray(matrices[joint])
                linear = transform[:3, :3]
                pos[use] = pos[use] @ linear.T + transform[:3, 3]
                norm[use] = norm[use] @ np.linalg.inv(linear)
                if np.linalg.det(linear) < 0:
                    flip = use[tris[:, 0]]
                    tris[flip] = tris[flip, ::-1]
            if not (np.isfinite(pos).all() and np.isfinite(norm).all()):
                raise ValueError("Nonfinite geometry")
            faces.extend((tris + len(points)).tolist())
            points.extend(pos.tolist())
            normals.extend(norm.tolist())
            owners.extend((doc["nodes"][k].get("name", str(k)), i, j, t)
                          for t, k in enumerate(slots[tris[:, 0]]))
    if not faces:
        raise ValueError("No opaque triangles to inspect")
    return np.asarray(points), np.asarray(faces), np.asarray(normals), owners


def coplanar_center(first, second, normal):
    """Clip in 3D, keeping the common interior. A shared edge has zero area."""
    poly = list(first)
    for a, b in zip(second, np.roll(second, -1, axis=0)):
        side = np.cross(normal, b-a)
        result = []
        for p, q in zip(poly, poly[1:]+poly[:1]):
            dp, dq = (p-a) @ side, (q-a) @ side
            if dp >= 0:
                result.append(p)
            if (dp < 0) != (dq < 0):
                result.append(p + dp/(dp-dq)*(q-p))
        poly = result
        if len(poly) < 3:
            return None
    offsets = np.asarray(poly)-poly[0]
    area = abs(np.cross(offsets[:-1], offsets[1:]).sum(axis=0) @ normal)/2
    return np.mean(poly, axis=0) if area > 0.5e-6 else None


def planar_pairs(triangles, normals):
    # BVH triangle overlaps can exclude coplanar pairs. Bin by plane, then
    # sweep along the longest axis in each bin. Verify against unrounded data.
    keys = np.column_stack((normals, (normals*triangles[:, 0]).sum(axis=1)))
    groups = defaultdict(list)
    for i, plane in enumerate(np.rint(keys*1e4).astype(np.int64).tolist()):
        groups[tuple(plane)].append(i)
    lo, hi = triangles.min(axis=1), triangles.max(axis=1)
    pairs = []
    for group in groups.values():
        if len(group) < 2:
            continue
        axis = (hi[group].max(axis=0)-lo[group].min(axis=0)).argmax()
        active = []
        u, v = (d for d in range(3) if d != axis)
        for i in sorted(group, key=lambda k: lo[k, axis]):
            active = [j for j in active if hi[j, axis] >= lo[i, axis]]
            for j in active:
                if (hi[i,u] >= lo[j,u] and hi[j,u] >= lo[i,u] and
                        hi[i,v] >= lo[j,v] and hi[j,v] >= lo[i,v]):
                    pairs.append((i, j))
            active.append(i)
    for start in range(0, len(pairs), 16000):
        f, g = np.asarray(pairs[start:start+16000]).T
        for a, b in ((f, g), (g, f)):
            # Reject a disjoint or merely touching pair before polygon clipping.
            span = triangles[b, None, :, :] - triangles[a, :, None, :]
            inward = np.cross(normals[a, None, :], np.roll(triangles[a], -1, axis=1)-triangles[a])
            projected = np.einsum("nik,nijk->nij", inward, span)
            valid = (projected.max(axis=2) > 1.e-11).all(axis=1)
            valid &= (abs((span[:, 0]*normals[a, None, :]).sum(axis=2)) <= 1.e-6).all(axis=1)
            if a is f:
                keep = valid
            else:
                keep &= valid
        for i, j in zip(f[keep], g[keep]):
            p = coplanar_center(triangles[i], triangles[j], normals[i])
            if p is not None:
                yield "coplanar_overlap", int(i), int(j), p


def crossings(tree, triangles, normals, weld):
    """Strict edge-through-face tests. Shared edges and tangencies do not count."""
    candidates = np.array([(x, y) for x, y in tree.overlap(tree) if x < y], dtype=int).reshape(-1, 2)
    for start in range(0, len(candidates), 32000):
        x, y = candidates[start:start+32000].T
        adjacent = (weld[x, :, None] == weld[y, None, :]).any(axis=(1, 2))
        a, b = x[~adjacent], y[~adjacent]
        # Grazing overlap is especially prone to thin, exposed slivers.
        same_side = (normals[a]*normals[b]).sum(axis=1) > math.cos(math.radians(35))
        a, b = a[same_side], b[same_side]
        for u, v in ((a, b), (b, a)):
            tri = triangles[u]
            plane = triangles[v]
            d = ((tri - plane[:, :1]) * normals[v, None, :]).sum(axis=2)
            for k in range(3):
                l = (k+1) % 3
                sel = (d[:, k] > .0001) & (d[:, l] < -.0001)
                if not sel.any():
                    continue
                t = d[sel, k] / (d[sel, k] - d[sel, l])
                hit = tri[sel, k] + t[:, None] * (tri[sel, l]-tri[sel, k])
                target = plane[sel]
                sides = np.cross(np.roll(target, -1, axis=1)-target, hit[:, None, :]-target)
                inside = ((sides * normals[v[sel], None, :]).sum(axis=2) > 1e-10).all(axis=1)
                for f, g, p in zip(u[sel][inside], v[sel][inside], hit[inside]):
                    yield "shallow_crossing", int(f), int(g), p


def inspect(positions, faces, normals, owners):
    tri = positions[faces]
    v = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    length = np.linalg.norm(v, axis=1)
    n = v / np.maximum(length[:, None], 1e-16)
    _, inverse = np.unique(np.rint(positions * 1e6).astype(np.int64), axis=0, return_inverse=True)
    weld = inverse.ravel()[faces]
    tree = BVHTree.FromPolygons(positions.tolist(), faces.tolist(), all_triangles=True)
    results = defaultdict(list)

    def witness(kind, p, f, direction, other=None):
        # Require a line of sight to the exterior. Opaque surfaces occlude
        # from both sides here, so this is a conservative sample of exposures.
        direction = Vector(direction).normalized()
        if not direction.length:
            return
        start = Vector(p)+direction*.00005
        if tree.ray_cast(start, direction)[0] is not None:
            # A normal ray can miss the exit on recessed rings and liners.
            if kind != "smoothed_fold" or all(
                    tree.ray_cast(start, ray)[0] is not None
                    for ray in (Vector(n[f]), Vector(n[other]))):
                return
        row = dict(point_m=[round(float(q), 6) for q in p], face=owners[f])
        if other is not None:
            row["other"] = owners[other]
        results[kind].append(row)

    edges = defaultdict(list)
    seen = {}
    doubles = set()
    for f, (a, b, c) in enumerate(weld.tolist()):
        key = tuple(sorted((a, b, c)))
        if key in seen:
            doubles.update((seen[key], f))
            witness("duplicate", tri[f].mean(axis=0), f, n[f], seen[key])
        seen[key] = f
        for k, (s, t) in enumerate(((a, b), (b, c), (c, a))):
            edges[min(s, t), max(s, t)].append((f, k))
    for links in edges.values():
        f, k = links[0]
        a, b = tri[f, k], tri[f, (k+1) % 3]
        center = (a+b)*.5
        if len(links) == 1:
            if np.linalg.norm(b-a) >= .012:
                witness("open_edge", center, f, n[f])
        elif len(links) == 2:
            g, j = links[1]
            if (n[f] @ n[g] < .26 and np.linalg.norm(a-b) >= .003 and
                    weld[f, k] != weld[g, j] and f not in doubles and g not in doubles):
                # A smooth normal crossing a sharp (>75 degree) fold can
                # make a flat annulus shade like the inside of a bowl.
                if all(normals[faces[f, (k+u)%3]] @ normals[faces[g, (j+1-u)%3]] > .999
                       for u in (0, 1)):
                    witness("smoothed_fold", center, f, n[f]+n[g], g)
    for kind, f, g, p in crossings(tree, tri, n, weld):
        witness(kind, p, f, n[f]+n[g], g)
    for kind, f, g, p in planar_pairs(tri, n):
        witness(kind, p, f, n[f], g)
    return {k: sorted(rows, key=lambda r: (r["face"], r["point_m"])) for k, rows in sorted(results.items())}


def visible(tree, frame, point):
    """Test the sightline up to half a millimetre short of the measured surface."""
    x, y, z = frame["eye_cm"]
    start = Vector((y*.01, z*.01, -x*.01))
    ray = Vector(point) - start
    return ray.length > .0005 and tree.ray_cast(start, ray.normalized(), ray.length-.0005)[0] is None


def check_sightlines(tree, findings, details):
    """A projected contact can be on the far side or behind a closed panel."""
    from exterior_preflight import in_frame

    contacts = defaultdict(list)
    for kind, rows in findings.items():
        for row in rows:
            contacts[kind, row["face"][0]].append(row["point_m"])
    missed = []
    for row in details["investigations"]:
        key = row["kind"], row["part"]
        a, b = (details["frames"][row[name]] for name in ("capture", "crosscheck"))
        # A second view can legitimately show the backing plate or the
        # reverse of a joint. At least one must expose the contact itself.
        if not any(in_frame(a, p, close=True) and in_frame(b, p) and (visible(tree, a, p) or visible(tree, b, p))
                   for p in contacts[key]):
            missed.append("/".join(key))
    if missed:
        raise ValueError("No direct sightline to a common measured point for " + ", ".join(missed))


def scan(path, details=None):
    pos, faces, norm, owners = geometry(*parse_glb(path))
    findings = inspect(pos, faces, norm, owners)
    if details is not None:
        tree = BVHTree.FromPolygons(pos.tolist(), faces.tolist(), all_triangles=True)
        check_sightlines(tree, findings, details)
    return dict(version=1, glb_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                opaque_triangles=len(faces), hits=findings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lod0", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--details", type=Path, help="Check registered camera sightlines against opaque geometry")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.out.suffix.lower() != ".json" or args.out.resolve() == args.lod0.resolve() or (
            args.details and args.out.resolve() == args.details.resolve()):
        raise ValueError("Select a separate JSON report")
    report = scan(args.lod0, json.loads(args.details.read_bytes()) if args.details else None)
    with args.out.open("w", encoding="utf-8") as file:
        json.dump(report, file, separators=(",", ":"))
    print("Exterior scan", report["opaque_triangles"], {k: len(v) for k, v in report["hits"].items()})
    if report["hits"].keys() & {"duplicate", "coplanar_overlap"}:
        raise ValueError("Exposed coincident opaque faces. Repair the GLB before review.")
