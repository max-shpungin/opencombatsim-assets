# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Anti-glare returns beside the KB-26A and the fixed instructor posts.

Owner 04 and 09 show the front edge turning down and in to meet the
camera bearer. Figure 1-14 and views 13 and 14 establish the rear deck
and arch. The compression against each stop and the radii are estimates.
Positions use local glTF millimetres. Keep the existing trim charts.
"""
import numpy as np

from bolster import Patch
from generate import unit
from structure import FINISH, SHELL, quad_indices


def shade(v, n, t, f, changed, smooth):
    # A split at the underside of the old roll was apparent in raking
    # light. Weight by corner angle so triangulation and UV splits do
    # not introduce a change of normal. Keep the pressed groove separate.
    tri = f[changed[f].any(1)]
    q = v[tri]
    face = unit(np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]))
    edges = unit(np.roll(q, -1, axis=1)-q)
    angle = np.arccos(np.clip(-(edges*np.roll(edges, 1, axis=1)).sum(2), -1., 1.))
    _, index = np.unique(v, axis=0, return_inverse=True)
    index = index.ravel()
    area = np.zeros_like(v)
    np.add.at(area, index[tri], angle[:, :, None]*face[:, None])
    n[smooth] = unit(area[index[smooth]])
    assert (n[tri]*face[:, None]).sum(2).min() > .50
    uv = t[tri]
    det = np.linalg.det(np.diff(uv, axis=1))
    half = np.linalg.det(np.diff(uv.astype('f2').astype(float), axis=1))
    assert (det*half > 0).all()


def shoulder(part, side):
    v, n, t, f = part.v, part.n, part.t, part.f
    # Retain the rear wall, lip against the deck and the bearing face
    # at x=80.65. Reform only the foam between the groove and the web.
    x, y, z = v.T
    u, w = t.T
    band = ((side*x > 80.64) & (side*x < 132.) & (y > -131.) &
            (y < -80.) & (z > -700.) & (z < -608.) & (u > 1400) & (u < 1740))
    grid = []
    for level in (1961, 1966, 1972, 1980, 1990, 1995, 2001, 2008):
        ids = np.flatnonzero(band & (w == level))
        assert len(ids) == 13
        grid.append(ids[np.argsort(-side*x[ids])])
    ids = np.stack(grid, axis=1)
    flip = [side, 1, 1]
    old = v[ids]*flip
    # Top and underside, then distance to the nose of each section.
    # Distribute the turn over three knots before the flat of the ear.
    path = np.array([
        (126., -81.2, 131.25, -99.15, 613.2),
        (121.3, -81.7, 129.55, -99.8, 611.7),
        (119.1, -83.7, 128.55, -100.4, 611.9),
        (118.25, -87.2, 127.55, -101.4, 613.1),
        (118.05, -92.45, 126.72, -103.46, 615.4),
        (117.52, -96.22, 125.55, -105.72, 618.7),
        (115.98, -99.81, 123.1, -108.53, 623.15),
        (112.98, -102.78, 118.32, -112.54, 628.95),
        (107.32, -105.05, 111.9, -116.74, 632.93),
        (100.46, -106.72, 103.5, -121.53, 634.67),
        (93.08, -108.01, 94.21, -125.33, 634.92),
        (85.28, -110.63, 85.12, -125.23, 635.79),
        (80.65, -113.85, 80.65, -121.10, 637.45)])
    across = np.array([.008, .039, .149, .393, .769, .923, 1., .972])[:, None]
    q = path[:, None, :2]*(1-across)+path[:, None, 2:4]*across
    d = path[:, 4:5]+[10., 6., 2., .08, .83, 3.9, 8.9, 15.]
    section = np.concatenate([q, -d[:, :, None]], axis=2)
    # Maintain the position of the metal-backed hem. Ease the free
    # edge into the flat closing plate without disturbing the fastener.
    section[-1] = old[-1]
    section[:, 0] = old[:, 0]
    section[:, 1] = .65*section[:, 1]+.35*old[:, 1]
    v[ids] = section*flip
    # The sewn line belongs on the turned underside. Keep grain and
    # stitch pitch constant through the narrowing of the inner radius.
    fade = np.clip(np.arange(1, 14)/4., 0., 1.)[:, None]
    t[ids, 0] += .55*(t[ids[:, 3], 0, None]-t[ids, 0])
    t[ids, 1] -= fade*[0., 1., 2., 4., 6., 6., 3., 0.]
    changed = np.zeros(len(v), bool)
    changed[ids] = True
    # Ease the toe into the capped end. Five additional points are
    # sufficient where the roll is compressed against the bearing.
    left, right = ids[-2:, 1:]
    cut = np.isin(f, [left, right]).all(1)
    assert cut.sum() == 12
    part.keep[cut] = False
    tip = .32*v[left[1:-1]] + .68*v[right[1:-1]]
    tip[:, 1:] += [[.2, .36], [-.08, .81], [-.86, .95], [-1.22, .66], [-1.36, .23]]
    uv = .36*t[left[1:-1]]+.64*t[right[1:-1]]
    middle = np.arange(len(v), len(v)+5)
    new = []
    for row in (np.stack([left[1:-1], middle]), np.stack([middle, right[1:-1]])):
        new.extend(row.ravel()[quad_indices(2, 5)[:, ::-1]])
    for a, b, step in ((0, 1, 1), (-1, -2, -1)):
        i, j, k = left[a], right[a], middle[a]
        end = np.array([[i, j, k], [i, k, left[b]], [j, right[b], k]])
        new.extend(end[:, ::step])
    new = np.array(new)[:, ::side]
    original = np.flatnonzero(changed)
    p = np.vstack([v, tip])
    m = np.vstack([n, np.zeros_like(tip)])
    changed = np.r_[changed, np.ones(5, bool)]
    shade(p, m, np.vstack([t, uv]), np.vstack([f[~cut], new]), changed, changed)
    n[original] = m[original]
    new[new >= len(v)] += part.offset-len(v)
    part.add(tip, m[-5:], uv, new-part.offset)



def rear_roll(v, n, t, f):
    # The foot of the shoe lies under the coaming. Maintain a round
    # section down to the overlap, then turn the lip into its bed.
    x, y, z = v.T
    u, w = t.T
    end = ((abs(x) > 370.) & (abs(x) < 412.) & (y > -228.) &
           (y < -178.) & (z > -696.) & (z < -630.) & (u > 1120.) &
           (u < 2015.) & (w >= 1961.) & (w <= 2008.))
    knots = [370.283, 379.213, 387.819, 396.118, 404.125, 411.856]
    assert np.isin(abs(x[end]).round(3), knots).all()
    levels = [1961, 1966, 1972, 1980, 1990, 1995, 2001, 2008]
    section = np.searchsorted(levels, w[end])
    s = abs(x[end])
    reach = np.interp(s, knots, [.23, 1.24, 2.18, 2.54, .55, 0.])
    push = np.interp(s, knots, [.14, 1.6, 4.32, 6.18, 1.15, 0.])
    y[end] -= push*np.array([0., .03, .06, .26, .71, .93, 1., .59])[section]
    z[end] += reach*np.array([0., .27, .78, 1., .93, .62, .27, 0.])[section]
    # Spread the dark backing across the actual width of its return.
    w[end] -= np.array([0., 0., 0., 0., 1., 1., 3., 4.])[section]
    shade(v, n, t, f, end, end)


def post(part, side):
    # The original flared web closes the opening behind the instructor
    # panel. Retain both long walls and carry the same top and bottom
    # thickness into a curved return behind the pad.
    flip = np.array([side, 1., 1.])
    v = part.v*flip
    crown = np.array([[420.75, -57.27, 810.75], [405.45, -53.23, 809.59],
                      [378.42, -46.27, 809.45], [379.46, -40.31, 657.58]])
    foot = np.array([[409.95, -87.4, 805.11], [401.4, -83.85, 782.60],
                     [379.50, -68.80, 781.52], [379.34, -75.90, 657.58]])
    points = np.vstack([crown, foot, [384.3, -71.45, 776.9], [403.4, -83.65, 777.9]])
    base = (np.abs(v[:, None]-points) < .001).all(2)
    assert base.sum(0).min() >= 1
    ids = np.argmax(base, axis=1)
    band = base[:, :8].any(1)
    remove = band[part.f].all(1) & (ids[part.f].min(1) < 4) & (ids[part.f].max(1) >= 4)
    assert remove.sum() == 6
    part.keep[remove] = False
    points = v[base.argmax(0)]
    # The wall was overhanging its bed by several millimetres at the
    # outboard return. Relieve both sides of the fold equally.
    moved = base[:, [5, 6, 8, 9]].any(1)
    part.v[moved, 2] -= 3.7
    points[[5, 6, 8, 9], 2] -= 3.7
    fixed = part.f[moved[part.f].any(1) & ~remove]
    a, b, c = part.v[fixed].transpose(1, 0, 2)
    face = unit(np.cross(b-a, c-a))
    assert (part.n[fixed]*face[:, None]).sum(2).min() > .61

    # Stationary arch, rounded shoulder and a recessed landing. The
    # inboard radius grows below the toe of the upright, then closes
    # as the folded sheet runs under the rubber.
    q = np.vstack([points[:8],
                   [405.12, -56.87, 808.91], [380.91, -50.01, 808.77],
                   [379.27, -49.63, 808.06], [378.52, -49.46, 806.26],
                   [404.42, -61.38, 805.93], [382.69, -54.65, 805.06],
                   [379.78, -54., 803.7], [378.74, -53.75, 800.58]])
    # Traverse from the outer wall towards the curved inner flank.
    faces = np.array([
        [0, 1, 8], [0, 8, 12], [0, 12, 4], [4, 12, 5],
        [1, 2, 9], [1, 9, 8], [2, 10, 9], [2, 11, 10],
        [8, 9, 13], [8, 13, 12], [9, 10, 14], [9, 14, 13],
        [10, 11, 15], [10, 15, 14],
        [12, 13, 5], [13, 6, 5], [13, 14, 6], [14, 15, 6],
        [2, 3, 11], [3, 15, 11], [3, 7, 15], [7, 6, 15]])
    # Develop the two quiet walls separately from the rounded face.
    for chunk in (faces[:4], faces[4:18], faces[18:]):
        used, tri = np.unique(chunk.ravel(), return_inverse=True)
        p = q[used]
        tri = tri.reshape(-1, 3)
        h, j, k = p[tri].transpose(1, 0, 2)
        norm = unit(np.cross(j-h, k-h))
        n = np.zeros_like(p)
        for i in range(3):
            np.add.at(n, tri[:, i], norm)
        n = unit(n)
        # Project along the average normal in the existing black tile.
        axis = unit(norm.mean(0))
        along = unit(np.cross([0., 1., 0.], axis))
        uv = [384, 128]+1.10*(p-p.mean(0))@np.array([along, np.cross(axis, along)]).T
        assert ((uv > [265, 9]) & (uv < [503, 247])).all()
        part.add(p*flip, n*flip, uv, tri[:, ::side])


def bearer(part, side):
    # The mounting lip used to thin from 1.9 to 1.1 mm and leave a
    # pointed projection beyond the camera. Seat a rolled constant-gauge
    # edge beneath it. The shoe and screw at x=74.5 are unchanged.
    x, y, z = part.v.T
    u, w = part.t.T
    keeper = ((side*x > 68.2) & (side*x < 98.01) & (y > -116.4) &
              (y < -104.) & (z > -636.01) & (z < -620.69) &
              (u > 1690.) & (w > 500.) & (w < 600.))
    old = keeper[part.f].all(1)
    assert 36 <= old.sum() <= 44 and np.array_equal(old, keeper[part.f].any(1))
    part.keep[old] = False
    flip = np.array([side, 1., 1.])

    def surface(q, tri, uv, normals=None):
        q = q.reshape(-1, 3)
        tri = np.array(tri)
        if normals is None:
            i, j, k = q[tri].transpose(1, 0, 2)
            face = unit(np.cross(j-i, k-i))
            normals = np.zeros_like(q)
            for h in range(3):
                np.add.at(normals, tri[:, h], face)
            normals = unit(normals)
        assert ((uv > [1720, 520]) & (uv < [2008, 595])).all()
        part.add(q*flip, normals*flip, uv, tri[:, ::side])

    arc = np.arange(4)*np.pi/6
    end = np.c_[np.sin(arc), np.cos(arc)]
    def flange(r, h):
        outline = np.vstack([[68.3, -624.45+r], [94.7, -624.45]+r*end,
                             [94.7+r, -635.4], [68.3, -635.4]])
        return np.c_[outline[:, 0], np.full(7, h), outline[:, 1]]

    lower = flange(2.56, -107.30)
    edge = flange(3.10, -106.75)
    upper = flange(3.10, -104.70)
    # Cast underside and three-segment corner. Develop the brushed
    # edge by its actual length around the end of the pressing.
    cap = [[6, 1, 0], [6, 2, 1], [6, 3, 2], [6, 4, 3], [6, 5, 4]]
    surface(lower, cap, [1860, 545]+2.65*(lower[:, [0, 2]]-[84., -628.]))
    rim = np.stack([lower[:6], edge[:6], upper[:6]])
    length = np.r_[0., np.linalg.norm(np.diff(edge[:6], axis=0), axis=1).cumsum()]
    radial = np.vstack([[0., 1.], end, [1., 0.]])
    around = np.c_[radial[:, 0], np.zeros(6), radial[:, 1]]
    n = np.vstack([unit(around-[0., 1.9, 0.]), unit(around-[0., .34, 0.]), around])
    uv = np.stack(np.meshgrid(1752+5.25*length, [548., 557., 575.]), axis=2)
    surface(rim, quad_indices(3, 6), uv, n)
    for i, j, axis in ((5, 6, 0), (6, 0, 2)):
        wall = np.array([lower[i], lower[j], edge[5 if i == 5 else 0], upper[i], upper[j]])
        faces = [[0, 1, 2], [1, 4, 2], [2, 4, 3]] if i == 5 else [[0, 1, 2], [0, 2, 3], [2, 4, 3]]
        surface(wall, faces, [1860, 559]+4.8*(wall[:, [axis, 1]]-wall[:, [axis, 1]].mean(0)))

    # The curved rib has a real toe, a level face and an enclosed
    # underside. Its lower heel enters the side of the bolted ear.
    web = np.array([[79.90, -116.35], [80.12, -112.72], [81.18, -109.34],
                    [83.72, -106.88], [91.10, -106.88], [86.21, -109.01],
                    [82.92, -111.88], [80.90, -116.35]])
    back = np.c_[web, np.full(len(web), -635.30)]
    nose = np.c_[web, np.full(len(web), -626.00)]
    plate = np.array([[0, 1, 7], [7, 1, 6], [1, 2, 6], [2, 5, 6], [2, 3, 5], [3, 4, 5]])
    uv = [1862, 556]+5.7*(web-[85., -111.65])
    surface(back, plate, uv)
    surface(nose, plate[:, ::-1], uv)
    for ids in ([0, 1, 2, 3], [4, 5, 6, 7], [7, 0]):
        q = np.stack([back[ids], nose[ids]])
        s = np.r_[0., np.linalg.norm(np.diff(web[ids], axis=0), axis=1).cumsum()]
        uv = np.stack(np.meshgrid(1810+5.3*s, [530., 581.]), axis=2)
        surface(q, quad_indices(2, len(ids))[:, ::-1], uv)


def apply(a, sheet, repack):
    pad = Patch(a, FINISH, 'Black rubber')
    frame = Patch(a, SHELL, 'F5E | Gull gray - castings and trim', 'Intercockpit_Bulkhead')
    support = Patch(a, FINISH, 'FS_36231_DARK_GULL_GRAY', 'Pilot_Fittings')
    for side in (-1, 1):
        shoulder(pad, side)
        post(frame, side)
        bearer(support, side)
    for part in (pad, frame, support):
        part.finish(a, repack)

    rear = 'Instructor_Panels', FINISH
    v, n, t, f = a.unpack(rear)
    rear_roll(v, n, t, f)
    a.put(rear, v, n, t, f)
