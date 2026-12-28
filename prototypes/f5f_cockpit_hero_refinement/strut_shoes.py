# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Seat the forward gussets and aft canopy doubler and dress both rocker wells.

Family photo 11 and owner 33 show the painted metal, bright breaks and
flush drives around the mechanism. The narrow removable runners, fastener
pitch and depth of the pressed return are estimates on the F-2 installation.
Keep all pivots, structural legs, seals and the whole 36 mm opening.
"""
import numpy as np
import cross_strips
from structure import Form, X, Y, Z, ALLOY, SHADOW, TRIM, cell, run, unit, tri_normals


def doubler(a, repack):
    # The aft doubler lies on the raked pressure frame. Both the upper
    # cheek and the lower gusset cover part of its 18 mm land. Fit six
    # flush drives between their toes. Preserve the four above each cheek
    # and the complete neighbouring strips in their existing charts.
    key = cross_strips.KEY
    p, n, uv, f = a.unpack(key)
    x, y, z = p.T
    u, v = uv.T
    row = (abs(z-.28*y-57.396) < .001) & (abs(u-544) < 23) & (v > 1086) & (v < 2034)
    mask = row[f].all(1)
    assert mask.sum() == 56 and np.array_equal(mask, row[f].any(1))
    faces = f[mask]
    mapped = uv[faces].copy()
    for side in (-1, 1):
        which = side*x[faces].mean(1) > 0
        tri = faces[which]
        assert len(tri) == 28
        edge = []
        station = np.full(len(p), -1)
        for sign in (-1, 1):
            ids = np.unique(tri)
            ids = ids[(u[ids]-544)*sign > 0]
            q, ind = np.unique(p[ids], axis=0, return_inverse=True)
            assert len(q) == 15
            order = np.argsort(q[:, 1])
            edge.append(q[order])
            station[ids] = np.argsort(order)[ind.ravel()]
        path = (edge[0]+edge[1])/2
        st = station[tri]
        s = run(path)[st]
        # Project across the rake onto the local tangent. Otherwise
        # screws on the sloped quadrants take on the shear of the web.
        tangent = unit(np.gradient(path, axis=0))
        corr = ((p[tri]-path[st])*tangent[st]).sum(2)
        # Clock alternate tools in the two original dies. End the UV
        # runs in blank paint, well short of the next shoulder. Only
        # the blank spans under the cheeks need to be shortened.
        centres = 52.+48.*np.arange(6)
        j = np.abs((s.max(1)+s.min(1))[:, None]/2-centres).argmin(1)
        die = cross_strips.CENTRES[2-j%2, None]
        delta = s-centres[j, None]
        active = station[tri].min(1) < 9
        assert active.sum() == 18
        new = die-3.94*np.clip(delta+corr, -42., 42.)
        mapped[which, :, 1] = np.where(active[:, None], new, uv[tri, 1])

    half = mapped.astype('f2').astype(float)
    assert (np.linalg.det(np.diff(uv[faces], axis=1))*np.linalg.det(np.diff(half, axis=1)) > 0).all()
    # All twenty centres and points on their outer shoulders must still
    # lie on this strip after half precision conversion.
    angle = np.arange(16)*np.pi/8
    rim = np.c_[np.cos(angle), np.sin(angle)]*5.66
    for index in (1, 2):
        centre = np.array([544., cross_strips.CENTRES[index]])
        size = np.array([cross_strips.WIDTH[index], cross_strips.ALONG])
        basis = (half[:, 1:]-half[:, :1]).transpose(0, 2, 1)
        q = centre+np.vstack(([0., 0.], rim))*size
        b = np.linalg.solve(basis, (q-half[:, :1]).transpose(0, 2, 1))
        assert (((b >= 0).all(1) & (b.sum(1) <= 1)).sum(0) == 10).all()
    rows, inverse = np.unique(np.c_[faces.ravel(), mapped.reshape(-1, 2)],
                              axis=0, return_inverse=True)
    ids = rows[:, 0].astype(int)
    f[mask] = len(p)+inverse.reshape(-1, 3)
    repack(a, key, np.vstack((p, p[ids])), np.vstack((n, n[ids])),
           np.vstack((uv, rows[:, 1:])), f, np.ones(len(f), bool))


def return_tip(bed, side):
    # enclosure.windblast, RFU mm. The upper end of the dark pressing
    # originally broke through the sloping upright. Joggle the tab and
    # its flush screw together. Leave the front of the foot at the two
    # exposed lower screws and keep the back and upright unchanged.
    x, y, z = bed.p.T
    h = x*side
    tip = (abs(h-383) < 9) & (z >= -91.01) & (z < -64) & (abs(y+356.8) < .23)
    screw = tip & (np.hypot(h-382.6, z+80) < 3.61)
    # A study can have the buried part of the head and inner walls trimmed.
    assert 4 <= screw.sum() <= 9
    outline = np.unique(np.c_[h, z][tip & ~screw].round(3), axis=0)
    assert np.array_equal(outline, [[377, -88], [379, -66], [385, -65],
                                    [389, -73], [390, -91]])
    front = (abs(y+356.8) < .001) & (bed.n[:, 1] > .999) & ~screw
    y[tip] -= 1.6
    # Average only across the shallow transition between the two flats.
    flat = bed.f[front[bed.f].all(1)]
    change = np.ptp(y[flat], axis=1) > 1.
    assert change.sum() == 2
    ids = np.unique(flat[change])
    acc = np.zeros_like(bed.n)
    np.add.at(acc, flat, tri_normals(bed.p[flat])[:, None])
    bed.n[ids] = unit(acc[ids])


def runner(bed, side, outer):
    # Work outwards from each existing lip, on the actual top plane of
    # its support. The slotted rocker passes between |X| = 365 and 401.
    def support(x, height):
        i, j, k = bed.p.T
        keep = (abs(i-side*x) < .001) & (abs(k-height) < .001) & (j < -1796) & (j > -2165)
        q = np.unique(bed.p[keep], axis=0)
        assert len(q) == 2 and np.ptp(q[:, 2]) < .0001
        return q[::-1]

    lo = support(365, -94.)
    fore, aft = -lo[:, 1]
    assert abs(fore-1805) < .001 and abs(aft-1922) < .001
    across = X*side*(1 if outer else -1)
    if outer:
        shelf = support(401, -94.55)
        assert -shelf[0, 1] < fore < aft < -shelf[1, 1]
        lo[:, [0, 2]] = shelf[:, [0, 2]]
        hi = lo+9*across
    else:
        hi = support(356, -94.)
        assert np.max(abs(lo+9*across-hi)) < .001
    foot = lo[0]+fore*Y
    height = foot[2]
    lip = lo+.70*Z-np.outer([1., -1.], Y)*(1.35*.7/1.6)
    offsets = np.array([fore+1.35, fore+28, aft-28, aft-1.35])
    top = foot+1.60*Z-np.outer(offsets, Y)
    panel = top[:, None]+np.outer([.82, 8.18], across)
    # Two countersunk drives in the grey land. Share only the flush
    # drive die. Both chart breaks lie in uniform enamel.
    for j in range(3):
        index = 1+int((j == 2) ^ outer ^ (side < 0))
        die = cross_strips.CENTRES[index]
        z = offsets[j:j+2]
        if j == 1:
            along = np.array([1490., 1622.])
        else:
            along = die+(z-(aft-9 if j else fore+9))*4.75
        uv = np.stack(np.meshgrid([532.96, 555.04], along), axis=-1)
        bed.grid(panel[j:j+2], Z, uv)

    # An oxidised vertical heel at the aperture, then a machined
    # shoulder. Split the long edges at the same stations as the face.
    bed.grid([lo, lip], -across,
             [cell(SHADOW, np.array([[-98., d], [98., d]])) for d in (-1., 1.)])
    fan = [[0, 1, 4], [4, 1, 5], [0, 4, 3], [0, 3, 2]]
    for j, base, axis, tile in ((0, lip, -across, ALLOY), (1, hi, across, TRIM)):
        points = np.vstack((base, panel[:, j]))
        normals = np.vstack(([unit(axis+.22*Z)]*2, [unit(.27*axis+Z)]*4))
        uv = cell(tile, np.c_[-points[:, 1]-1863.5, points[:, 2]-height]*1.7)
        bed.piece(points, normals, uv, fan)
    for j, axis in ((0, Y), (-1, -Y)):
        points = np.vstack((lo[j], hi[j], panel[j, 1], panel[j, 0], lip[j]))
        uv = cell(TRIM, (points-foot)@np.stack((across, Z)).T*8.)
        bed.piece(points, unit(axis+1.35/1.6*Z), uv, [[0, 1, 4], [4, 1, 2], [4, 2, 3]])


def apply(a, sheet, repack):
    doubler(a, repack)
    bed = Form(a, 'Intercockpit_Bulkhead')
    for side in (-1, 1):
        return_tip(bed, side)
        for outer in (False, True):
            runner(bed, side, outer)
    assert len(np.vstack(bed.fresh)) == 88
    bed.finish(a, repack)
