# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pilot knee fixing, footwell shades and leg brace returns, local glTF mm.

The F-2 plates establish the console and seat locations. The exposed
fastener station and the radii of these small formed returns are fits.
Keep the established knees, lamp apertures and handgrip-driven roots.
"""
import numpy as np

from quadrants import Batch
from structure import SHELL, X, Z, unit, run
from wall_caps import drive


def battery(a):
    # The BATT wall begins at 279.8. The vertical leg of the pilot arch
    # exposes just 3.8 mm there, less than the existing 5.4 mm drive.
    # The shoulder gives 4.616 mm to the flange edge, 4.596 to BATT
    # and 3.305 to the underlying plate, each measured from the axis.
    b = Batch(a, ('Pilot_Panels', SHELL))
    old = np.array([280., -566., -683.78])
    shift = np.array([-4.75, 52.5, 0.])
    pick = (np.linalg.norm(b.v-old, axis=1) < 2.72)[b.f].all(1)
    ids = np.unique(b.f[pick])
    assert not np.isin(ids, b.f[~pick]).any()
    if pick.sum() == 8:
        # In production wall_caps supplied the whole clocked head.
        assert len(ids) == 9 and np.sum(abs(b.v[ids, 2]+684) < .001) == 8
        b.v[ids] += shift
    else:
        # The earlier trimmed export retains just its four inner sectors.
        assert pick.sum() == 4
        cap, faces = drive((b.v, b.n, b.t, b.f), old, Z, 2.7, 8)
        cap[:, :3] += shift
        b.replace(pick, (cap[:, :3], cap[:, 3:6], cap[:, 6:], faces), 0)
    b.end()


def turn(b, points, end, inset, depth, chart, texels, tips=None):
    # Separate the two tangents of the formed edge. The first and
    # last points are shared with the original terminal triangles.
    outside, inside, normals = [], [], []
    for p, delta, back in zip(points, inset, depth, strict=True):
        ids = np.flatnonzero(np.max(abs(b.v-p), axis=1) < .001)
        plane = b.n[ids]@end > .99
        i, = ids[plane]
        wall = ids[~plane]
        base = b.v[i].copy()
        b.v[wall] -= back*end
        if end[2]:
            b.t[wall, 1] -= back*end[2]*(238/46)
        else:
            b.t[wall, 0] -= back*end[0]*5.75
        b.v[i] += delta
        b.t[i] += delta@chart
        outside.append(base-back*end)
        inside.append(b.v[i])
        normals.append(b.n[wall[np.argmax(b.n[wall]@(-delta))]])
    outer, inner, normal = map(np.array, (outside, inside, normals))
    assert np.allclose(outer[[0, -1]], inner[[0, -1]])
    # Finish each short turn as a triangle at the two common ends.
    length = len(points)
    j = np.arange(length-1)
    f = np.vstack((np.c_[j, j+1, j+length+1][:-1],
                   np.c_[j, j+length+1, j+length][1:]))
    v = np.vstack((outer, inner))
    n = np.vstack((normal, np.tile(end, (length, 1))))
    n[0] = unit(normal[1]+end)
    n[-1] = unit(normal[-2]+end)
    if tips is not None:
        # The two swept tips meet both tangents at the same point.
        # Preserve the separate rear fold along the short terminal face.
        for i, tangent in zip((0, -1), tips):
            same = np.max(abs(b.v-points[i]), axis=1) < .001
            match = same & ((b.n@end > .99) | (b.n@tangent > .8))
            assert match.sum() == 2
            n[i] = b.n[match] = unit(tangent)
    u, w, density = texels
    along = w+density*run(outer)
    width = density*np.linalg.norm(outer-inner, axis=1)
    t = np.vstack((np.c_[u+width, along], np.c_[np.full(length, u), along]))
    p = v[f]
    face = unit(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]))
    dot = (n[f]*face[:, None]).sum(2)
    assert (dot.min(1)*dot.max(1) > .01).all(), dot
    rev = dot[:, 0] < 0
    f[rev] = f[rev, ::-1]
    assert abs(np.linalg.det(np.diff(t.astype('f2').astype(float)[f], axis=1))).min() > 1.
    ids, index = np.unique(f, return_inverse=True)
    b.add(0, (v[ids], n[ids], t[ids], index.reshape(-1, 3)))


def shade(b, side, direction):
    # Form the ends of the 46 mm shroud. Keep the sloping lower lip
    # and both wall contacts beside the recessed pane. The return
    # tapers to the first tangent near the panel and at the open slot.
    z = -434+23*direction
    points = np.array([[281.875, -771.3, z], [276.875, -777, z],
                       [274.375, -785, z], [274.375, -791, z],
                       [275.675, -791.7, z]])*[side, 1, 1]
    inset = np.array([[0., 0., 0.], [1.26, -.80, 0.], [1.55, -.20, 0.],
                      [.87, -.06, 0.], [0., 0., 0.]])*[side, 1, 1]
    turn(b, points, direction*Z, inset, [0., 1.55, 1.68, 1.1, 0.],
         np.array([[1, 0], [0, -1], [0, 0]])*(119/48), (114, 64, 5.2))


def brace(b, side):
    # The 6 mm centre of each shoe turns towards the pilot's leg.
    # Ease the forward corner within the existing swept section.
    points = np.array([[213., -11, -189], [213, 0, -193], [213, 38, -193],
                       [213, 53, -188], [213, 62, -180], [213, 64, -177]])*[side, 1, 1]
    inset = np.array([[0., 0., 0.], [0., .25, 1.48], [0., -.22, 1.48],
                      [0., -.78, 1.29], [0., -.88, .79], [0., 0., 0.]])
    # Clip the two free tips back along the existing extrusion.
    for i, amount in [(0, 3.4), (-1, 3.1)]:
        mask = np.max(abs(b.v-points[i]), axis=1) < .001
        b.t[mask & (abs(b.n[:, 0]) < .01), 0] += side*amount*5.75
        b.v[mask, 0] += side*amount
        points[i, 0] += side*amount
    turn(b, points, -side*X, inset, [0., 1.52, 1.52, 1.5, 1.22, 0.],
         np.array([[0, 0], [0, -1], [-1, 0]])*5.75, (1800, 305, 5.),
         np.array([[-.12*side, -.36, -.93], [-.14*side, .96, -.27]]))


def apply(a, sheet, repack):
    battery(a)
    done = set()
    for station in ('Front', 'Rear'):
        tub = Batch(a, ('CockpitTub_'+station, SHELL))
        for side in (-1, 1):
            for direction in (-1, 1):
                shade(tub, side, direction)
        tub.end()
        # The seats share the complete brace primitive. Batch.end updates
        # the matching source runs on both copies.
        key = 'EjectionSeat_braces_'+station, 'Northrop_Albedo_PBR'
        index = a.parts[key]['indices']
        if index not in done:
            shoes = Batch(a, key)
            for side in (-1, 1):
                brace(shoes, side)
            shoes.end()
            done.add(index)
