# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inscribed sleeves for telescoping parts that share a moving centre line.

The measurements below are in GLB local mm, from the rings of bcccc792e9e4.
Do not put a cap across the moving rod, or shrink the sleeve through it.
"""
from math import tau
import numpy as np

from geometry import Part, components, unit
from sections import surface
from simplify import collapse


def join(pc, pieces):
    assert pieces, pc.name
    return Part(pc.name, pc.driver, *(np.concatenate([getattr(q, k) for q in pieces])
                                      for k in ("tri", "finish", "mat")))


def sleeve(pc, air, axis, rings, sides, chips, facets=None, base=None):
    """Smooth sides. Each level samples the same ring centres and extents."""
    m = air.rest[pc.name] if base is None else base
    d = m[:3, :3] @ unit(np.array(axis))
    u = unit(np.cross(np.eye(3)[np.argmin(abs(d))], d))
    v = np.cross(d, u)
    angle = np.arange(sides)*tau/sides
    radial = np.cos(angle[:, None])*u + np.sin(angle[:, None])*v
    ids = np.arange(sides) if facets is None else np.asarray(facets)
    corners = np.column_stack([ids, (ids+1) % sides, ids, (ids+1) % sides])
    indices = np.array([[0, 1, 2], [1, 3, 2]])
    out = []
    for ((start, r1), (end, r2)), mat in zip(zip(rings, rings[1:]), chips, strict=True):
        p = m[:3, 3] + (start*d + radial*r1)*.001
        q = m[:3, 3] + (end*d + radial*r2)*.001
        tri = np.concatenate([p[corners[:, :2]], q[corners[:, 2:]]], 1)[:, indices]
        n = unit(radial - (r2-r1)/(end-start)*d)[corners[:, indices]]
        out.append(surface(pc, tri.reshape(-1, 3, 3), mat, normals=n.reshape(-1, 3, 3)))
    return join(pc, out)


def fittings(pc, specs):
    sels = components(pc)
    return [collapse(pc.select(sels[idx]), count) for idx, count in specs if count]


def pistons(pc, key, air, lod):
    k = lod-1
    if key in ("PetalJack", "PetalRod"):
        jack = key == "PetalJack"
        rings = [(2.8, 3.05), (44, 3.05)] if jack else [(-59, 1.65), (-2.6, 1.65)]
        sides = ((5, 4, 5) if jack else (4, 3, 5))[k]
        q = sleeve(pc, air, [0, 0, 1], rings, sides, [67 if jack else 75], [0] if k == 2 else None)
        return q.select([0 if jack else 1]) if lod == 3 else q
    if key in ("BrakeJack", "BrakeRod"):
        jack = key == "BrakeJack"
        if jack:
            rings = [(9, 10), (25, 18), (202, 18), (221, 20)] if k == 0 else [(12, 17), (221, 19)]
        else:
            rings = [(30, 7.8), (300.4, 7.8)]
        n = ((8, 7, 4) if jack else (7, 5, 3))[k]
        return sleeve(pc, air, [0, 0, 1], rings, n, [48 if jack else 17]*(len(rings)-1))
    if key in ("Piston", "Stay"):
        stay = key == "Stay"
        rings = [(0, 17.4), (536, 16)] if stay else [(-537, 8.4), (0, 10.6)]
        return sleeve(pc, air, [0, 1, 0], rings, (9, 6, 4)[k], [3 if stay else 6],
                      [0, 2] if k == 2 else None)
    if key in ("NoseRam", "NoseStage", "NoseSlider", "Stroke_Nose", "LandingGear_Nose"):
        axis = [0, -1, 0]
        if key == "NoseRam":
            return sleeve(pc, air, axis, [(114, 30), (321, 30)], (14, 10, 6)[k], [17])
        if key == "NoseStage":
            return sleeve(pc, air, axis, [(109, 35), (314, 35)], (14, 10, 8)[k], [48])
        if key == "NoseSlider":
            rings = [(312, 46), (349.3, 46), (359.2, 42), (385.8, 46)] if not k else [(312, 46), (385.8, 46)]
            return sleeve(pc, air, axis, rings, (10, 7, 4)[k], [48]*(len(rings)-1))
        if key == "LandingGear_Nose":
            rings = ([(0, 51), (44, 51), (110, 42), (234, 47), (311, 47)] if not k else
                     [(0, 51), (311, 47)])
            cylinder = sleeve(pc, air, axis, rings, (11, 8, 5)[k], [48]*(len(rings)-1))
            return join(pc, [cylinder] + fittings(pc, [(5, (38, 16, 0)[k]), (7, (19, 8, 0)[k]),
                                                      (9, (12, 7, 0)[k]), (10, (12, 7, 0)[k])]))
        rings = [(334.1, (27, 26, 24)[k]), (539.5, (27, 26, 24)[k]), (544.9, 40), (761, 36)]
        if k == 2:
            rings = [(334.1, 22), (761, 30)]
        cylinder = sleeve(pc, air, axis, rings, (12, 6, 4)[k], [17, 48, 48][:len(rings)-1])
        return join(pc, [cylinder] + fittings(pc, [(idx, n[k]) for idx, n in (
            (13, (36, 14, 0)), (17, (24, 12, 4)), (19, (24, 12, 4)),
            (18, (16, 0, 0)), (20, (16, 0, 0)), (23, (24, 8, 0)))]))
    if key in ("Stroke_Main", "LandingGear_Main"):
        # Outward rake obtained from the upper and lower centres on the oleo.
        axis = [-.2682168 if pc.name.endswith("_L") else .2682168, -.9633586, 0]
        if key == "LandingGear_Main":
            rings = [(0, 57), (64, 55), (108, 47), (250, 46), (260, 52), (319.5, 52)] if not k else (
                     [(0, 57), (108, 47), (319.5, 52)] if k == 1 else [(0, 57), (319.5, 52)])
            cylinder = sleeve(pc, air, axis, rings, (12, 7, 5)[k], [48]*(len(rings)-1))
            return join(pc, [cylinder]+fittings(pc, [(9, (60, 22, 0)[k]), (16, (18, 8, 0)[k]),
                                                    (17, (18, 8, 0)[k])]))
        rings = [(276.6, 32), (446.7, 32), (451.1, 45), (630.1, 39)]
        if k == 2:
            rings = [(276.6, 27), (630.1, 39)]
        cylinder = sleeve(pc, air, axis, rings, (14, 7, 4)[k], [17, 48, 48][:len(rings)-1])
        return join(pc, [cylinder]+fittings(pc, [(21, (104, 40, 10)[k]), (23, (40, 13, 0)[k]),
                                                (28, (38, 0, 0)[k])]))
    return None


# Keep the brackets, rather than sealing a subpixel hinge bore with a cap.
SUPPORTS = {
    "MainBearing": (8, 9, 10, 11),
    "NoseBearing": (14, 15, 16, 17, 18, 19, 20, 21),
    "SideBraceMount": (3, 4),
    "JackBearing": (3, 4, 5, 6),
    "ScissorTop_Main": (4, 5),
    "ScissorFoot_Main": (7, 8),
    "Fittings_Hook": (4, 35, 36),
    "Hood_Link": (0,),
}

def hub(pc, air, lod):
    """Keep a continuous rim between the moving tire and the spinning wheel.

    Resample the original paired sidewalls and bell, including the recessed
    outer face of the hub and the small polished edge. The tire flexes beyond
    this ring, separately from wheel spin. Diameters are measured in metres.
    """
    count = (24, 16, 8)[lod-1]
    a = np.arange(count) * tau/count
    yz = np.column_stack([a*0, np.cos(a), np.sin(a)])
    outer = air.rest[pc.name][:3, 3]
    section = pc.xyz[components(pc)[1]].reshape(-1, 3) - outer
    r = np.linalg.norm(section[:, 1:], axis=1)
    edge = abs(section[r.argmax(), 0])
    scale = r.max() / .2234
    result = []
    for sign in [-1., 1.]:
        x = np.array([sign, 0., 0.])
        loops = {
            1: [(.0415, .055), (.0313, .120), (.0742, .159)],
            2: [(.036, .108), (.0742, .159)],
            3: []
        }[lod]
        finishes = {1: [48, 15, 6, 72], 2: [15, 48, 72], 3: [18]}[lod]
        center = outer + x*(.071*scale if lod == 1 else .051*scale)
        rings = [outer + x*t*scale + yz*r0*scale for t, r0 in loops]
        radius = (.122 if pc.name.endswith("Nose") else .173) if lod == 3 else (r.max()+.001)
        rings.append(outer + x*edge + yz*radius)
        for k, ring in enumerate(rings):
            if not k:
                tri = np.stack([np.broadcast_to(center, ring.shape), ring, np.roll(ring, -1, 0)], axis=1)
            else:
                prev = rings[k-1]
                tri = np.stack([prev, ring, np.roll(ring, -1, 0), np.roll(prev, -1, 0)], axis=1)
                tri = tri[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3, 3)
            if sign < 0:
                tri = tri[:, ::-1]
            n = np.broadcast_to(x, tri.shape)
            result.append(surface(pc, tri, finishes[k], normals=n))
    return join(pc, result)


def tip_rail(pc):
    """Far contour. Keep the long slot between the two launcher lips clear."""
    sign = -1. if pc.name.endswith("_L") else 1.
    def corners(t, profile):
        return np.array([[sign*x, y, t] for x, y in profile])*.001
    section = [(3945, 1271), (4056, 1283), (4064, 1315), (4033, 1310),
               (4033, 1350), (4064, 1345), (4056, 1377), (3945, 1389)]
    p, q = corners(1326.5, section), corners(3065.5, section)
    triangles = []
    for i, j in enumerate([1, 2, 3, 4, 5, 6, 7, 0]):
        triangles.extend([[p[i], p[j], q[i]], [p[j], q[j], q[i]]])
    for depth, ring, reverse in [(699.5, p, True), (3499.5, q, False)]:
        tip = corners(depth, [(4058, 1330)])[0]
        for i, j in [(0, 1), (1, 2), (2, 5), (5, 6), (6, 7), (7, 0)]:
            triangles.append([ring[i], tip, ring[j]] if reverse else [ring[i], ring[j], tip])
    tri = np.asarray(triangles)
    # The adapter is a different LOD0 island from the launcher. Its thin
    # inboard tongue overlaps the wing box at 3878..3880 mm. Keep both
    # faces between wing and rail and the tapered clearance for the flaps.
    profile = [(1330,2167.5), (1368,2314.5), (1368,2611.5),
               (1330,3019.5), (1292,2611.5), (1292,2314.5)]
    a,b = [np.array([[x*sign,1330+(y-1330)*s,z] for y,z in profile])*.001
           for x,s in ((3878,10/38), (3960,1.))]
    support = []
    for i in range(6):
        j = (i+1)%6
        support.extend([[a[i],a[j],b[j]], [a[i],b[j],b[i]]])
    for i in range(1,5):
        support.extend([[a[0],a[i+1],a[i]], [b[0],b[i],b[i+1]]])
    tri = np.concatenate([tri,support])
    return surface(pc, tri[:, ::-1] if sign < 0 else tri, 15)
