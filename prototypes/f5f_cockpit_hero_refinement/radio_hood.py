# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2. Carry the shelf across the ARC-164 and align the pilot scope shoe.

The pilot display in figures 1-13/1-14 is offset. The rack is not.
Use the existing two panel datums. Owner views 01 and 02 inform the
relationship of the lower lip to the chart. Radii and fit are estimates.
Local station right, forward, up, mm. Retain all mounted control geometry.
"""
import numpy as np
from ledge_fit import END, TURNS, rail
from quadrants import Batch, F, join
from sill_fit import bodies, ears, strip, surface
from structure import gltf, rfu, unit


def bridge(b, rear):
    # Replace the opposing internal caps with the exact longitudinal rows.
    # Resolve each rim from the installed mesh, including any round-trip
    # float quantisation. Roll the normals through the join without yaw.
    groups = []
    for j, sign in enumerate((-1, 1)):
        template = rail(2*rear+j)[0][:12]
        mask = ((abs(b.v[:, 0]-75.6*sign) < .001) &
                (b.v[:, 1] > -402.1) & (b.v[:, 1] < -395.4) &
                (b.v[:, 2] < -678.9) & (b.v[:, 2] > -705.1))
        cap = mask[b.f].all(1)
        assert cap.sum() == 9
        b.keep[cap] = False
        ids = np.flatnonzero(mask & (abs(b.n[:, 0]) < .1))
        assert len(ids) == 12
        ids = ids[np.argsort(b.t[ids, 1])]
        assert np.max(abs(template-b.v[ids])) < .001
        b.n[ids, 0] = 0.
        b.n[ids] = unit(b.n[ids])
        groups.append(ids)
    left, right = groups
    assert np.max(abs(b.n[left]-b.n[right])) < .001
    # The same developed roll and the same y coordinates as the two
    # flanks. Use a separate length of the existing unmarked roll stock.
    x, y = TURNS[2-2*rear][:2]
    yy = y + b.t[left, 1] - TURNS[2*rear][1]
    b.add('Black rubber', strip(b.v[left], b.v[right], b.n[left], b.n[right],
                                np.c_[x+49+0*yy, yy], np.c_[x+202+0*yy, yy]))


def extrude(section, normals, widths, end, center, stock, uv):
    # One affine projection on each end. The front bead uses developed
    # coordinates to avoid stretching a flat chart around its nose.
    section = np.array(section)
    normals = unit(np.array(normals))
    # Split the developed strip on the hidden heel.
    if end is not None:
        section, normals, end = (np.roll(q, 3, axis=0) for q in (section, normals, end))
    rows, parts = [], []
    x, y = TURNS[stock][:2]
    n = len(section)
    for width, roll in widths:
        p = section if not roll else np.array(end)
        v = np.c_[np.full(n, center+width), p]
        d = unit(np.c_[np.full(n, roll), normals])
        t = np.c_[np.full(n+1, x+183+1.3*width), y+np.array(uv)]
        order = np.arange(n+1) % n
        rows.append((v[order], d[order], t))
        if abs(width) == widths[-1][0]:
            direction = np.sign(width)
            face = unit(np.array([direction, 0., 0.])+.24*d)
            chart = np.array(END[:2])+[42, 32]+(p-(p.max(0)+p.min(0))/2)*[1.95, -3.]
            parts.append(surface(v, face, chart, ears(p)))
    for (v, d, t), (w, e, u) in zip(rows, rows[1:]):
        parts.append(strip(v, w, d, e, t, u))
    v, d, t, f = join(*parts)
    _, ids = np.unique(v, axis=0, return_inverse=True)
    loops = ids.ravel()[f]
    edges = np.vstack([loops[:, [j-1, j]] for j in range(3)])
    assert len(set(map(tuple, edges))) == len(edges)
    assert set(map(tuple, edges)) == set(map(tuple, edges[:, ::-1]))
    return gltf(v), gltf(d), t, f


def saddle(rear):
    # The lower edge runs down the rack at 14 degrees. The upper edge
    # traces the underside of the rail, then returns behind the panel.
    rack = -404.34809
    heel = rack - (717.46-683.02)*np.tan(np.deg2rad(14.))
    return extrude(
        [(718., -412.56), (717.46, heel), (683.02, rack),
         (682.46, -403.73), (682.24, -403.36), (682.24, -402.06),
         (682.42, -401.53), (683.1, -401.0714), (686., -401.17),
         (705., -402.08), (705., -398.), (715.4, -398.), (718., -399.2)],
        [(1, -.6), (.13, -1), (-.34, -1), (-.76, -.75), (-1, -.2),
         (-1, .1), (-.8, .7), (-.15, 1), (.04, 1), (-.65, .7),
         (-.7, .7), (.18, 1), (1, .55)],
        [(-74.55, 0), (74.55, 0)], None, 0., 2*rear+1,
        [4, 5, 14, 15, 16, 18, 19, 20, 21, 26, 29, 33, 34, 36])


def shoe():
    # Lower flat of the scope bezel is 140 wide at x=16, f=665.3...670.
    # The case behind is 134 wide and 2 higher. Round the corners in both
    # axes. Follow the roll down with a recessed foot under the casing.
    p = [(665.35, -396.0), (665.60, -395.37), (666.27, -395.),
         (670., -395.), (670.40, -393.55), (671.3, -393.),
         (686., -393.), (686., -395.50), (680.88, -396.53),
         (679.34, -397.97), (667.47, -397.97), (666.32, -397.68),
         (665.65, -397.04)]
    cap = [(666.1, -396.05), (666.29, -395.77), (666.69, -395.58),
           (670.45, -395.58), (670.90, -394.13), (671.7, -393.58),
           (685.45, -393.58), (685.45, -395.03), (680.51, -396.04),
           (679., -397.39), (667.48, -397.39), (666.85, -397.24),
           (666.36, -396.78)]
    return extrude(
        p, [(-1, .14), (-.73, .76), (-.08, 1), (-.56, .77), (-.85, .64),
            (-.24, 1), (1, 1), (1, -.8), (.48, -1), (.3, -1),
            (-.06, -1), (-.53, -.89), (-.87, -.49)],
        [(-66.97, -1.75), (-66.13, 0.), (66.13, 0.), (66.97, 1.75)],
        cap, 16., 2, [12, 14, 16, 18, 19, 20, 22, 23, 24, 31, 33, 35, 36, 37])


def apply(a, sheet, repack):
    for rear, seat in enumerate(('Pilot', 'Instructor')):
        b = Batch(a, (seat+'_Panels', F))
        ids, _, lo, hi = bodies(rfu(b.v), b.f)
        def match(x, forward, up):
            mask = ((abs(lo[:, 0]+x) < .01) & (abs(hi[:, 0]-x) < .01) &
                    (abs(lo[:, 1]-forward) < .01) & (abs(lo[:, 2]-up) < .01))
            assert mask.sum() == 1
            return mask[ids]
        bridge(b, rear)
        b.replace(match(74.55, 682.24, -412.872), saddle(rear), 'FS_37038_INSIGNIA_FLAT_BLACK')
        if not rear:
            b.replace(match(67., 665.386, -398.1), shoe(), 'SATIN_BLACK_PHENOLIC')
        b.end()
