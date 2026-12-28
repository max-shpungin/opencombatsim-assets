# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Locate planar islands and long tapered strips on opaque aircraft geometry in mesh-local metres."""

import argparse
from collections import defaultdict
import math
from pathlib import Path

from rigid_skin import _rows


def planar_parts(points, indices, minimum):
    """Weld coincident positions within one primitive, including hard edges and UV splits."""
    vertices = {}
    remap = [vertices.setdefault(tuple(round(x, 6) for x in p), len(vertices)) for p in points]
    positions = list(vertices)
    faces, edges = [], defaultdict(list)
    it = iter(indices)
    for tri in zip(it, it, it, strict=True):
        a, b, c = sorted(remap[i] for i in tri)
        if a == b or b == c:
            continue
        for edge in ((a, b), (a, c), (b, c)):
            edges[edge].append(len(faces))
        faces.append((a, b, c))
    # Touching tips and several vanes meeting at a single seam are separate islands.
    neighbors = [[] for _ in faces]
    for sides in edges.values():
        if len(sides) == 2:
            a, b = sides
            neighbors[a].append(b)
            neighbors[b].append(a)
    del edges
    visited = set()
    for start in range(len(faces)):
        if start in visited:
            continue
        todo, group, distinct = [start], set(), set()
        overlaps = False
        while todo:
            face = todo.pop()
            if face in visited:
                continue
            visited.add(face)
            group.update(faces[face])
            overlaps |= faces[face] in distinct
            distinct.add(faces[face])
            todo.extend(neighbors[face])
        xyz = [positions[i] for i in group]
        lo, hi = (tuple(map(f, zip(*xyz))) for f in (min, max))
        if math.dist(lo, hi) < minimum:
            continue
        # Choose a well-spaced basis to avoid unstable normals on very thin triangles.
        a = xyz[0]
        b = max(xyz, key=lambda p: math.dist(a, p))
        x, y, z = (j - i for i, j in zip(a, b))

        def cross(p):
            u, v, w = (j - i for i, j in zip(a, p))
            return y*w - z*v, z*u - x*w, x*v - y*u

        n = max(map(cross, xyz), key=lambda v: math.hypot(*v))
        scale = math.hypot(*n)
        if scale and all(abs(sum(k*(q-r) for k, q, r in zip(n, p, a))) <= 1e-5 * scale for p in xyz):
            yield (math.dist(lo, hi), tuple(round((i+j)/2, 4) for i, j in zip(lo, hi)),
                   len(group), overlaps)


def scan_meshes(doc, binary, minimum=0.06):
    for i, mesh in enumerate(doc["meshes"]):
        for j, prim in enumerate(mesh["primitives"]):
            material = doc["materials"][prim["material"]] if "material" in prim else {}
            if material.get("alphaMode", "OPAQUE") != "OPAQUE" or prim.get("mode", 4) != 4:
                continue
            _, points = _rows(doc, binary, prim["attributes"]["POSITION"], "VEC3", (5126,))
            points = list(points)
            if "indices" in prim:
                _, indices = _rows(doc, binary, prim["indices"], "SCALAR", (5121, 5123, 5125))
                indices = (k for k, in indices)
            else:
                indices = range(len(points))
            for span, center, count, overlaps in planar_parts(points, indices, minimum):
                yield span, f"{mesh.get('name', i)} / {j}", center, count, overlaps


def tapered_spans(points, indices, normals, minimum):
    """Find adjacent triangles interpolating similar normal arcs across very unequal widths.

    A cone can have continuous radial normals yet display triangular bands in
    a highlight. Its two parallel ring chords turn through the same angle at
    different spatial rates. Subdivide along the taper before increasing sides.
    """
    def delta(a, b):
        return tuple(x-y for x, y in zip(a, b))

    def cosine(a, b):
        denominator = math.hypot(*a) * math.hypot(*b)
        return sum(x*y for x, y in zip(a, b))/denominator if denominator else 0

    # Work in position space. A UV seam can split either end of the diagonal.
    diagonals = {}
    it = iter(indices)
    for tri in zip(it, it, it, strict=True):
        lengths = [math.dist(points[tri[j-1]], points[tri[j]]) for j in range(3)]
        if max(lengths) < minimum or min(lengths) < 1e-6:
            continue
        j = lengths.index(min(lengths))
        u, v, tip = tri[j-1], tri[j], tri[(j+1) % 3]
        if cosine(normals[u], normals[v]) > math.cos(math.radians(2)):
            continue
        for a, b in ((u, v), (v, u)):
            p, q = tuple(points[a]), tuple(points[tip])
            if math.dist(p, q) < minimum:
                continue
            other = diagonals.pop((q, p), None)
            if other is None:
                diagonals[p, q] = (a, b, lengths[j])
                continue
            c, d, width = other
            ratio = max(width, lengths[j])/min(width, lengths[j])
            if ratio < 4 or tuple(points[b]) == tuple(points[d]):
                continue
            # The two end chords run in opposite directions around the quad.
            chord = delta(points[b], p)
            turn = delta(normals[b], normals[a])
            if (cosine(chord, delta(q, points[d])) < .995 or abs(cosine(chord, delta(q, p))) > .5
                    or cosine(turn, delta(normals[c], normals[d])) < .95
                    or cosine(turn, delta(normals[c], normals[a])) < .75):
                continue
            yield ratio, tuple(round((x+y)/2, 4) for x, y in zip(p, q))


def scan_tapers(doc, binary, minimum=0.06):
    for i, mesh in enumerate(doc["meshes"]):
        for j, prim in enumerate(mesh["primitives"]):
            material = doc["materials"][prim["material"]] if "material" in prim else {}
            attrs = prim["attributes"]
            if (material.get("alphaMode", "OPAQUE") != "OPAQUE" or prim.get("mode", 4) != 4
                    or "NORMAL" not in attrs):
                continue
            pos, norm = (list(_rows(doc, binary, attrs[k], "VEC3", (5126,))[1]) for k in ("POSITION", "NORMAL"))
            idx = (k for k, in _rows(doc, binary, prim["indices"], "SCALAR", (5121, 5123, 5125))[1]) \
                if "indices" in prim else range(len(pos))
            hits = list(tapered_spans(pos, idx, norm, minimum))
            if hits:
                ratio, center = max(hits)
                yield ratio, f"{mesh.get('name', i)} / {j}", center, len(hits)


if __name__ == "__main__":
    from verify_exterior import parse_glb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lod0", type=Path)
    parser.add_argument("--min-span", type=float, default=0.06, help="Minimum local bounding diagonal, metres")
    args = parser.parse_args()
    doc, binary = parse_glb(args.lod0)
    rows = sorted(scan_meshes(doc, binary, args.min_span), reverse=True)
    for span, name, center, count, overlaps in rows:
        extra = " coincident triangles" if overlaps else ""
        print(f"{span:.3f} m  {name}  center {center}  {count} vertices{extra}")
    print(f"{len(rows)} planar islands to inspect. Material splits and real plates can be intentional.")
    for ratio, name, center, count in sorted(scan_tapers(doc, binary, args.min_span), reverse=True):
        print(f"Inspect tapered reflection on {name}: {count} spans, widest ratio {ratio:.1f} at {center}")
