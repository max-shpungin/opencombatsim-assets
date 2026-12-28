# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Re-loft the aft roll of each installed radar palm casting, local glTF mm.

Owner 03 and 20 guide the softened shoulders. The radii and concealed
outboard return are estimates. Use after acquisition has fitted the dies.
Keep the ramp, wheel well, ACQ cheek and the original two enamel strips.
"""
import numpy as np
from generate import unit
from quadrants import Batch, F, join


def cage(p):
    # The wheel's closely spaced transverse stations continue right
    # around the back. Read the seven original section points between
    # the inclined bed and the lower aft return, left to right.
    _, y, z = p.T
    masks = ((y > 16.7) & (z > -16.3) & (z < -13.3),
             (y > 17.5) & (z > -5) & (z < -4),
             (y > 16) & (z > 11) & (z < 14),
             (y > 12.4) & (z > 22.9) & (z < 28),
             (y > 4.2) & (z > 31.2) & (z < 38.1),
             (y > -5.6) & (y < -5.1) & (z > 34.4),
             ((y < -21) & (y > -24) & (z > 38.8)) |
             ((y < -18.5) & (y > -19.1) & (z > 33.9)))
    rows = np.array([np.flatnonzero(m) for m in masks])
    assert rows.shape == (7, 13)
    return rows


def shoulder(a, b):
    # Extra section through the wide inboard shoulder. Project the chord
    # into each end tangent plane for a cubic through the existing rails.
    delta = b[:, :3] - a[:, :3]

    def tangent(n):
        along = delta - np.sum(n*delta, axis=1, keepdims=True)*n
        return unit(along)*np.linalg.norm(delta, axis=1, keepdims=True)

    t = .58
    u = 1-t
    section = a*u + b*t
    section[:, :3] += u*t*(u*tangent(a[:, 3:]) - t*tangent(b[:, 3:]) + (t-u)*delta)
    section[:, 3:] = unit(section[:, 3:])
    return section


def profile(stations, spans):
    # Keep the transverse taper from the chord bisectors. Solve the
    # other two components for unit speed tangent to each station.
    p, n = stations[..., :3], stations[..., 3:]
    edge = np.diff(p, axis=0)
    lengths = np.linalg.norm(edge, axis=-1, keepdims=True)
    d = unit(edge)
    tangent = unit(np.concatenate([d[:1], d[1:]+d[:-1], d[-1:]]))
    side = unit(n[..., 1:])
    dx = tangent[..., :1]
    along = -dx*n[..., :1]/np.linalg.norm(n[..., 1:], axis=-1, keepdims=True)
    across = np.sqrt(1-dx*dx-along*along)
    tangent[..., 1:] = side[..., ::-1]*[-1, 1]*across + side*along
    for k, count in enumerate(spans):
        for i in range(1, count+1):
            if k+1 == len(spans) and i == count:
                return
            t = i/count
            u = 1-t
            pos = p[k]*u + p[k+1]*t
            pos += u*t*((u*tangent[k] - t*tangent[k+1])*lengths[k] + (t-u)*edge[k])
            yield np.c_[pos, unit(u*n[k] + t*n[k+1])]


def bridge(lo, hi):
    # All rows run left to right. Keep every original edge on the
    # wheel and foot interfaces, including the narrow 0.1 mm steps.
    i = j = 0
    while i < len(lo)-1 or j < len(hi)-1:
        if j == len(hi)-1 or (i+1 < len(lo) and
                abs(lo[i+1, 0] - hi[j, 0]) <= abs(hi[j+1, 0] - lo[i, 0])):
            yield lo[i], hi[j], lo[i+1]
            i += 1
        else:
            yield lo[i], hi[j], hi[j+1]
            j += 1


def chart(tri, rear, side=False):
    # Match acquisition.casting at both seams. Only the outboard side
    # takes the planar projection. Keep the rubbed inboard roll continuous.
    rows, back = np.unique(np.array(tri).reshape(-1, 6), axis=0, return_inverse=True)
    x, y, z = rows[:, :3].T
    if side:
        u, w = 86+27*rear+1.64*z, 820.1-1.32*y
    else:
        angle = np.arctan2(z, y)
        u = 51+99*rear+1.32*(x+1.02*np.clip(x-22.7, 0, 3.4))
        w = 700.1+34.2*angle-5*np.sin(1.55*angle)
    return rows[:, :3], rows[:, 3:], np.c_[u, w], back.reshape(-1, 3)


def skin(data, rear):
    # Release the paired well samples on broad surfaces. Redistribute
    # them around the faster turn over the aft third of the casting.
    spans = (2, 2, 3, 3, 3, 3)
    stations = data[:, [1, 2, 9, 10, 11]]
    inset = shoulder(stations[:, 3], stations[:, 4])
    stations = np.concatenate((stations[:, :4], inset[:, None], stations[:, 4:]), axis=1)
    rows = [data[0, 1:-1], *profile(stations, spans), data[-1, 1:-1]]
    faces = [tri for lo, hi in zip(rows, rows[1:]) for tri in bridge(lo, hi)]
    indices = np.r_[0, np.cumsum(spans)]
    for side in (0, -1):
        inner = np.array([r[side] for r in rows])
        outer = data[:, side]
        strip = []
        for k, (a, b) in enumerate(zip(indices, indices[1:])):
            mid = (a+b)//2
            strip.extend((outer[k if j < mid else k+1], inner[j+1], inner[j]) for j in range(a, b))
            strip.append((outer[k], outer[k+1], inner[mid]))
        if side == 0:
            outboard = chart(strip, rear, side=True)
        else:
            faces.extend(tri[::-1] for tri in strip)
    return join(chart(faces, rear), outboard)


def return_lip(p, n, q, rear):
    # The six-edge outboard opening climbs 4.34 mm above the top plate.
    # Form the missing return from one buried end to the other. All
    # remaining underside edges are already inside the mounting plate.
    edges = {(i, j) for tri in q for i, j in zip(tri, np.roll(tri, -1))}
    border = {i: j for i, j in edges if (j, i) not in edges and min(p[i, 0], p[j, 0]) < -19}
    start, = set(border) - set(border.values())
    chain = [start]
    for _ in range(6):
        chain.append(border[chain[-1]])
    assert len(border) == 6 and p[chain[0], 2] < -40
    v = p[chain]
    assert (v[[0, -1], 1] < -27).all() and (v[1:-1, 1] > -26.4).all()
    f = np.array([(0, 6, 3), (3, 6, 4), (4, 6, 5), (0, 3, 1), (1, 3, 2)])
    t = [86+27*rear, 820.1] + v[:, [2, 0]]*[1.64, 1.32]
    return v, n[chain], t, f


def remodel(b, rear):
    run = 'Palm casting enamel'
    start = 0
    for name, count in b.runs:
        if name == run:
            break
        start += count
    assert name == run and count == 522
    origin = np.array([-384, -480, -194])
    idx = b.f[start:start+count].ravel()
    p, first, inv = np.unique(b.v[idx]-origin, axis=0, return_index=True, return_inverse=True)
    normals = b.n[idx[first]]
    grid = cage(p)
    q = inv.reshape(-1, 3)
    select = np.isin(q, grid).all(1)
    assert select.sum() == 144
    v, n, t, f = join(skin(np.c_[p, normals][grid], rear), return_lip(p, normals, q, rear))
    assert len(f) == 219 and (t > [16, 624]).all() and (t < [194, 854]).all()
    a0, a1, a2 = v[f].transpose(1, 0, 2)
    face = unit(np.cross(a1-a0, a2-a0))
    assert (np.sum(n[f]*face[:, None], axis=2) > .2).all()
    for precision in ('float32', 'float16'):
        uv = t[f].astype('float32').astype(precision).astype(float)
        assert (np.linalg.det(uv[:, 1:]-uv[:, :1]) < 0).all()
    mask = np.zeros(len(b.f), bool)
    mask[start:start+count] = select
    b.replace(mask, (v+origin, n, t, f), run)
    b.end()


def apply(a, sheet, repack):
    for rear, station in enumerate(('Pilot_Panels', 'Instructor_Panels')):
        remodel(Batch(a, (station, F)), rear)
