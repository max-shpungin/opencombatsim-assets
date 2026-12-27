# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure occupied and empty runs in study-defined boxes on a parked GLB.

Registered opaque geometry only. A section cannot identify an object by
appearance, prove its support or certify movement. Check each lead in UE.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


def inspect_registered(model, register):
    script = Path(__file__).resolve()
    result = subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec",
                             "--python-exit-code", "2", "-P", str(script), "--",
                             str(model.resolve()), str(register.resolve())],
                            capture_output=True, text=True, errors="replace", timeout=120)
    rows = [s for s in result.stdout.splitlines() if s.startswith("OCS_STATIONS ")]
    if result.returncode or len(rows) != 1:
        raise ValueError("Inconclusive station check. " + (result.stdout + result.stderr)[-1000:])
    report = json.loads(rows[0].split(" ", 1)[1])
    for key, file in (("glb_sha256", model), ("register_sha256", register)):
        if report[key] != hashlib.sha256(file.read_bytes()).hexdigest():
            raise ValueError("Station evidence changed during inspection")
    return report


def clipped_interval(face, low, high, axis):
    """Clip to the box before projecting. A vertex census misses long thin parts."""
    poly = list(face)
    for limit, sign in ((low, 1), (high, -1)):
        for dim in range(3):
            clipped = []
            prev = poly[-1]
            a = sign*(prev[dim]-limit[dim])
            for point in poly:
                b = sign*(point[dim]-limit[dim])
                if (a < 0) != (b < 0):
                    clipped.append(prev + (point-prev)*(a/(a-b)))
                if b >= 0:
                    clipped.append(point)
                prev, a = point, b
            if len(clipped) < 3:
                return None
            poly = clipped
    # Edge-only and point contacts have no clipped surface.
    rel = np.asarray(poly[1:])-poly[0]
    if np.linalg.norm(np.cross(rel[:-1], rel[1:]).sum(0)) < 1e-8:
        return None
    coords = [v[axis] for v in poly]
    return float(min(coords)), float(max(coords))


def runs(intervals, start, end):
    """Union of projected surfaces, including gaps at each end of the box."""
    spans = []
    for a, b in sorted(intervals):
        if b-a <= 1e-7:
            continue
        if spans and a <= spans[-1][1]+1e-5:
            spans[-1][1] = max(b, spans[-1][1])
        else:
            spans.append([a, b])
    gaps = [(a, b) for a, b in zip([start]+[s[1] for s in spans],
                                    [s[0] for s in spans]+[end]) if a < b]
    longest = max(gaps, key=lambda p: p[1]-p[0], default=None)
    return (max((b-a for a, b in spans), default=0.),
            longest[1]-longest[0] if longest else 0., longest)


def panel_genus(faces, center, radius):
    """Return handle count for one orientable closed panel located by a vertex.

    Weld only micron-scale normal and UV splits. Each vertex must have
    exactly one cyclic link. This also rejects shells touching at a point.
    """
    points, ix = np.unique(faces.reshape(-1, 3).round(3), axis=0, return_inverse=True)
    seeds = set(np.flatnonzero(np.linalg.norm(points-center, axis=1) < radius))
    if not seeds:
        return None, "missing anchor"
    links = {}
    for a, b, c in ix.reshape(-1, 3).tolist():
        for u, v, w in ((a, b, c), (b, c, a), (c, a, b)):
            links.setdefault(u, []).append((v, w))
    visited, todo, corners = set(), [next(iter(seeds))], 0
    while todo:
        u = todo.pop()
        if u in visited:
            continue
        visited.add(u)
        ring = dict(links[u])
        n = len(ring)
        if n < 3 or n != len(links[u]) or u in ring or set(ring) != set(ring.values()):
            return None, "open edge, duplicate or winding fault"
        start = v = next(iter(ring))
        while v in ring:
            todo.append(v)
            v = ring.pop(v)
        if v != start or ring:
            return None, "disconnected vertex link"
        corners += n
    if seeds - visited:
        return None, "ambiguous anchor"
    # Each face has three corners and every edge has two incident faces.
    chi = len(visited) - corners//2 + corners//3
    if corners % 6 or chi % 2 or chi > 2:
        return None, "invalid Euler characteristic"
    return (2-chi)//2, None


def panel_check(faces, owners, row):
    if set(row) != {"name", "reference", "node", "anchor_mm", "radius_mm", "through_holes"}:
        raise ValueError("Incomplete panel registration")
    node, center = row["node"], np.asarray(row["anchor_mm"], dtype=float)
    radius, expected = row["radius_mm"], row["through_holes"]
    if (not isinstance(node, str) or not node.strip() or center.shape != (3,) or not np.isfinite(center).all()
            or type(radius) not in (int, float) or not 0 < radius < float("inf")
            or type(expected) is not int or expected < 0):
        raise ValueError("Invalid panel registration")
    panel = faces[[o[0] == node for o in owners]]
    count, issue = panel_genus(panel, center, radius)
    return dict(name=row["name"], reference=row["reference"], node=node,
                expected_holes=expected, measured_handles=count, inconclusive=issue,
                flag=count != expected, failed=["through_holes"] if count != expected else [])


def measure(vertices, triangles, owners, config):
    """Input coordinates are glTF scene millimetres, right/up/aft."""
    if config["schema"] != "ocs.stations.v1" or not config["stations"]:
        raise ValueError("Missing station inventory")
    if config["expected_checks"] != len(config["stations"]):
        raise ValueError("Station count changed")
    faces = vertices[triangles]
    if not len(faces) or len(faces) != len(owners) or not np.isfinite(faces).all():
        raise ValueError("Invalid station geometry")
    lo, hi = faces.min(axis=1), faces.max(axis=1)
    known = {o[0] for o in owners}
    checks, names = [], set()
    limits = {"min_solid_mm", "max_solid_mm", "max_clear_mm"}
    for row in config["stations"]:
        name, ref = row["name"], row["reference"]
        if not isinstance(name, str) or not name.strip() or name in names or not isinstance(ref, str) or not ref.strip():
            raise ValueError("Need a unique station name and a reference")
        names.add(name)
        if "through_holes" in row:
            checks.append(panel_check(faces, owners, row))
            continue
        axis = row["axis"]
        low, high = np.asarray(row["low_mm"], dtype=float), np.asarray(row["high_mm"], dtype=float)
        if (type(axis) is not int or axis not in range(3) or low.shape != (3,) or high.shape != (3,)
                or not np.isfinite([low, high]).all() or np.any(high <= low)):
            raise ValueError(f"Invalid bounds for {name}")
        nodes = row["nodes"]
        if not isinstance(nodes, list) or not nodes or set(nodes)-known:
            raise ValueError(f"Check node registration for {name}")
        if (not limits.intersection(row) or
                row.keys() - limits - {"low_mm", "high_mm", "axis", "nodes", "name", "reference"} or
                any(type(row[k]) not in (int, float) or not 0 <= row[k] <= high[axis]-low[axis]
                    for k in limits.intersection(row)) or
                row.get("min_solid_mm", 0) > row.get("max_solid_mm", float("inf"))):
            raise ValueError(f"Invalid station limits for {name}")
        possible = np.flatnonzero((hi >= low).all(1) & (lo <= high).all(1))
        intervals = []
        for i in possible:
            if owners[i][0] in nodes:
                span = clipped_interval(faces[i], low, high, axis)
                if span is not None:
                    intervals.append(span)
        solid, clear, gap = runs(intervals, float(low[axis]), float(high[axis]))
        misses = [key for key, value in (("min_solid_mm", solid), ("max_solid_mm", solid),
                                          ("max_clear_mm", clear))
                  if key in row and (value < row[key]-1e-5 if key == "min_solid_mm" else value > row[key]+1e-5)]
        checks.append(dict(name=name, reference=ref, solid_mm=round(solid, 4), clear_mm=round(clear, 4),
                           largest_gap_mm=[round(x, 4) for x in gap] if gap else None,
                           clipped_triangles=len(intervals), failed=misses, flag=bool(misses)))
    return dict(tested=len(checks), flags=sum(r["flag"] for r in checks), checks=checks)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proto"))
    from scan_exterior_contacts import geometry, parse_glb
    model, register = map(Path, sys.argv[sys.argv.index("--")+1:])
    payload = register.read_bytes()
    fingerprint = hashlib.sha256(model.read_bytes()).hexdigest()
    v, f, _, owners = geometry(*parse_glb(model))
    report = measure(v*1000, f, owners, json.loads(payload))
    print("OCS_STATIONS " + json.dumps(dict(glb_sha256=fingerprint,
                                           register_sha256=hashlib.sha256(payload).hexdigest(), **report)))
