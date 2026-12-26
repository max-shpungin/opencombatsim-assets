# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Far-field strips sampled from bcccc792e9e4. Coordinates below are mm.

Recover the silhouette with fewer sections while retaining the wheel-well
cutout, both original hinge lines and the glass surround as separate pieces.
"""
import numpy as np

from geometry import components, face_cross, unit
from mechanisms import join
from outline import borders, characteristic
from sections import surface


def skinned(pc, vertices, triangles, toward, chip=23):
    """An indexed panel with area-weighted shared normals."""
    p = np.asarray(vertices, dtype=float) * .001
    ids = np.array(triangles, dtype=int)
    fn = face_cross(p[ids])
    rev = fn @ np.asarray(toward) < 0
    ids[rev] = ids[rev, ::-1]
    n = np.zeros_like(p)
    for col in ids.T:
        np.add.at(n, col, face_cross(p[ids]))
    return surface(pc, p[ids], chip, normals=unit(n)[ids])


def strip(pc, rows, toward, chip=23):
    rows = np.array(rows)
    nx, ny = rows.shape[:2]
    ix = np.arange(nx*ny).reshape(nx, ny)[:-1, :-1].ravel()
    tris = (ix[:, None] + np.array([0, 1, ny, 1, ny+1, ny])).reshape(-1, 3)
    return skinned(pc, rows.reshape(-1, 3), tris, toward, chip)


def wing(pc):
    sign = -1 if pc.name.endswith("_L") else 1
    panels = []
    # (span, height at the leading and trailing hinge, fore/aft limits)
    # Both hinge lines taper in elevation. Open the underside where the
    # strut traverses the inboard panel. Do not triangulate across that gap.
    for up in (True, False):
        direction = (0, 1 if up else -1, 0)
        y0, y1 = (1378, 1361) if up else (1282, 1299)
        # The outer wing thins to about 38 mm at the rail.
        y4, y5 = (1349, 1346) if up else (1311, 1314)
        a = [[sign*1428, y0, 1111], [sign*1421, 1387 if up else 1273, 1714.5],
             [sign*1421, 1370 if up else 1290, 2404.5], [sign*1421, y1, 2648]]
        b = [[sign*1740, 1374 if up else 1286, 1272], [sign*1740, 1382 if up else 1277, 1714.5],
             [sign*1740, 1367 if up else 1292, 2404.5], [sign*1740, 1359 if up else 1301, 2650]]
        c = [[sign*2500, 1366 if up else 1294, 1655], [sign*2500, 1370 if up else 1290, 1955],
             [sign*2500, 1365 if up else 1295, 2460], [sign*2500, 1354 if up else 1306, 2654]]
        d = [[sign*3880, y4, 2349], [sign*3880, 1350 if up else 1310, 2446],
             [sign*3880, 1349 if up else 1311, 2528], [sign*3880, y5, 2662]]
        panels.append(strip(pc, [b, c, d], direction))
        e = [[sign*905, 1412 if up else 1241, 1010], [sign*905, 1403 if up else 1256, 1714.5],
             [sign*905, 1377 if up else 1283, 2404.5], [sign*905, 1366 if up else 1294, 2643]]
        f = [[sign*738, 1418 if up else 1241, 1010], [sign*716, 1406 if up else 1256, 1714.5],
             [sign*738, 1377 if up else 1283, 2404.5], [sign*760, 1367 if up else 1294, 2636]]
        root = np.array([f, e, a, b])
        if up:
            panels.append(strip(pc, root, direction))
        else:
            panels.append(strip(pc, root[:, :2], direction))
            panels.append(strip(pc, root[:, 2:], direction))
        panels.append(strip(pc, [[f[3], e[3]], [[sign*756, 1332, 3316],
                                                [sign*905, 1332 if up else 1328, 3304]]], direction))
        # The root extensions turn forward sharply ahead of the movable flap.
        lex = [[sign*892, 1252, -935.5], [sign*843, 1397 if up else 1210, -43],
               [sign*780, 1431 if up else 1229, 549], f[0], e[0], a[0],
               [sign*1428, 1332 if up else 1328, 652],
               [sign*1185, 1254 if up else 1252, -619], [sign*905, 1252, -794],
               [sign*1010, 1392 if up else 1231, 310]]
        panels.append(skinned(pc, lex, [[0, 1, 8], [1, 7, 8], [1, 9, 7], [1, 2, 9],
                                        [2, 3, 4], [2, 4, 9], [4, 5, 9], [5, 6, 9], [6, 7, 9]],
                              direction))
    return join(pc, panels)


def strut_door(pc):
    # Sample the two skins of the narrow neck, not a diagonal from the
    # hinge to the bottom of the wide wheel cover.
    sign = -1 if pc.name.endswith("_L") else 1
    pieces = []
    for side in [1, -1]:
        offset = 0 if side == 1 else -6
        rows = []
        for x, y, half in [(1683, 1260, 164.5), (1879, 827, 164.5),
                           (1954, 651, 337.5), (2086, 325, 337.5)]:
            rows.append([[sign*(x+offset), y+offset/3, 2059.5+d*half] for d in [-1, 1]])
        pieces.append(strip(pc, rows, (sign*side, 0, 0), 15))
    return join(pc, pieces)


def well_skirt(pc):
    # One C-shaped strip from the gear opening to the wing root.
    sign = -1 if pc.name.endswith("_L") else 1
    rows = []
    for x, y, x1, y1, z1 in [(274, 1057, 274, 1056, 1656), (610, 1062, 624, 1122, 1602),
                              (760, 1074, 767, 1252, 1440), (1260, 1128, 1260, 1272, 1439),
                              (1570, 1168, 1740, 1282, 1439), (1740, 1207, 1890, 1284, 1519)]:
        rows.append([[x, y, 1714.5], [x1, y1, z1]])
    rows += [[[1740, 1207, 1900], [1952, 1290, 1714.5]],
             [[1740, 1207, 2280], [1952, 1296, 2404.5]]]
    for x, y, x1, y1, z1 in [(1740, 1207, 1916, 1300, 2533), (1570, 1168, 1740, 1303, 2635),
                              (1260, 1128, 1260, 1300, 2635), (760, 1074, 766, 1298, 2633),
                              (610, 1062, 650, 1134, 2528), (274, 1057, 274, 1065, 2462)]:
        rows.append([[x, y, 2404.5], [x1, y1, z1]])
    return strip(pc, np.array(rows)*[sign, 1, 1], [0, -1, 0], 15)


def arc(pc):
    """Pair simplified inner and outer contours on the original hood frame."""
    loops = list(borders(pc.select(pc.finish == 22)))
    paths = []
    for chain in loops:
        pts = characteristic(chain, .010)[:-1]
        a = np.arctan2(pts[:, 2]+1.7, pts[:, 0])
        pts = pts[a.argsort()]
        paths.append(pts)
    a, b = paths
    v = np.concatenate([a, b])
    i = j = 0
    tris = []
    while i < len(a) or j < len(b):
        u, w = i % len(a), j % len(b)
        s, t = (u+1) % len(a), (w+1) % len(b)
        if j == len(b) or (i < len(a) and np.linalg.norm(a[s]-b[w]) < np.linalg.norm(b[t]-a[u])):
            tris.append([u, s, len(a)+w])
            i += 1
        else:
            tris.append([u, len(a)+t, len(a)+w])
            j += 1
    xyz = v[np.asarray(tris)]
    ctr = xyz.mean(1)
    n = unit((xyz-[0., 1.985, 0.])*[1., 1., 0.])
    flip = (face_cross(xyz)*n.mean(1)).sum(1) < 0
    xyz[flip] = xyz[flip, ::-1]
    n[flip] = n[flip, ::-1]
    # The rolled inner edge is visible against the sky with the hood up.
    inner = (xyz-.004*n)[:, ::-1]
    return join(pc, [surface(pc, xyz, 23, normals=n), surface(pc, inner, 7, normals=-n[:, ::-1])])

def chute_housing(pc, lid):
    """Open elliptical tail fairing. Both ends fit the moving cover at rest."""
    a = np.arange(8)*np.pi/4
    rows = ([(96., 66., 2016., 6634.), (84., 51., 2016., 6950.)] if lid else
            [(101., 62., 2011., 5939.), (109., 80., 2002., 6614.)])
    p, q = [np.column_stack([rx*np.cos(a), cy+ry*np.sin(a), np.full(len(a), z)])
            for rx, ry, cy, z in rows]
    # Keep the deployment end open on the stationary section.
    rows = np.stack([p, np.roll(p, -1, 0), q, np.roll(q, -1, 0)], 1)
    f = [[0, 1, 2], [1, 3, 2]]
    xyz = rows[:, f].reshape(-1, 3, 3)
    n = unit(np.column_stack([np.cos(a), np.sin(a)*1.25, np.zeros(len(a))]))
    n = np.stack([n, np.roll(n, -1, 0)]*2, 1)[:, f].reshape(-1, 3, 3)
    if lid:
        cap = np.stack([np.broadcast_to(q.mean(0), q.shape), q, np.roll(q, -1, 0)], 1)
        xyz = np.concatenate([xyz, cap])
        n = np.concatenate([n, np.broadcast_to([0., 0., 1.], cap.shape)])
    return surface(pc, xyz*.001, 15, normals=n)


def landing_well(pc):
    """Keep a shallow opaque stop behind the round lamp, inside the aperture."""
    s = -1 if pc.name.endswith("_L") else 1
    return strip(pc, [[[s*461, 1136, 29], [s*461, 1136, 240]],
                      [[s*645, 1171, 29], [s*645, 1171, 240]]], [0, -1, 0], 0)


def nose_leaf(pc):
    rows = []
    for x in [-150, 0, 150]:
        y = (1017.5, 1013.6) if x else (997, 997)
        rows.append([[x, y[0], -4377.5], [x, y[1], -3284.5]])
    outer = strip(pc, rows, [0, -1, 0], 15)
    inner = strip(pc, np.array(rows)+[0, 7, 0], [0, 1, 0], 15)
    return join(pc, [outer, inner])
