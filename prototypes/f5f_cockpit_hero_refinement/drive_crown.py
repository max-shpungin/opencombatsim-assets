# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Straight slotted drives on the F-2 fixed panels. Local glTF millimetres.

Owner 20 shows the flat drive within the rolled surround. Owner 16 and 22
inform the smaller panel fixings. Exposed rises and the occupied notch
beside the pilot's aft breaker wing are fitted estimates. Keep the original
driver clocking, tangent relief and installed support of each head.
"""
import numpy as np

from iff_bank import TILE
from layout import intercom
from quadrants import F, H, INSTRUCTOR, PILOT
from rim_stock import SLOT


# Span the middle of the dished washer with one triangle. Work out to
# the twelve original edge chords without a peak through the screwdriver.
FLAT = np.array([[0, 4, 8], [0, 2, 4], [4, 6, 8], [8, 10, 0],
                 [0, 1, 2], [2, 3, 4], [4, 5, 6], [6, 7, 8], [8, 9, 10], [10, 11, 0]])


def heads(t, f, tile, count):
    poles = np.flatnonzero(np.linalg.norm(t-tile, axis=1) < .001)
    assert len(poles) == count
    for i in poles:
        take = np.flatnonzero((f == i).any(1))
        edge = np.setdiff1d(f[take], i)
        assert len(edge) == len(take) and len(edge) in (8, 10, 12)
        # Each fan is an independent island, even at a formed return.
        assert np.isin(f, edge).any(1).sum() == len(take)
        yield i, take, edge


def shallow(v, n, i, edge, rise, inset=0.):
    # These faces sit on the plate. Flattening all the way to the rim
    # would put the drive and its backing at the same depth. Compress
    # about their contact plane so even a recessed rim keeps exactly
    # the same intersection with the plate, including the ends of the slot.
    up = n[i]
    delta = v[i]-v[edge].mean(0)
    assert np.linalg.norm(delta-rise*up) < .001
    exposed = .15 if inset else .11
    v[i] -= (rise-inset-exposed)*up
    if inset:
        v[edge] += inset*(1-exposed/(rise-inset))*up


def breaker(a, v, edge, origin, up, stock):
    # The aft post cuts the outer rim. One MS25212 pitch still hits
    # the post. Move this pressing four notches forward on the same
    # rail to clear the return and the approach along the drive axis.
    w, _, t, f = stock
    forward = np.cross(up, [1., 0., 0.])
    shift = 4*9.525*forward
    foot = ((np.linalg.norm(w-origin, axis=1) < 8.5)
            & (t[:, 0] >= 16) & (t[:, 0] <= 118)
            & ((t[:, 1] == 1070) | (t[:, 1] == 1096)))
    faces = foot[f]
    assert not (faces.any(1) & ~faces.all(1)).any()
    # Eight faces before the backing pass. Some can have been removed
    # when examining an already trimmed installation.
    assert 3 <= faces.all(1).sum() <= 8
    lip = foot & (t[:, 1] == 1070)
    assert 2 <= foot.sum()-lip.sum() <= 4
    assert abs((w[foot & ~lip]-origin)@up+5.75).max() < .001
    assert np.linalg.norm(w[lip, None]-v[edge], axis=2).min(1).max() < .001
    w[foot] += shift
    v[edge] += shift
    # Both fixed meshes share the pilot frame. Require separation of
    # the full moved die from each actual tub triangle, including its feet.
    p, _, _, g = a.unpack(('CockpitTub_Front', 'E3_shell_Paint_PBR'))
    die = np.vstack([v[edge], w[foot]])
    gap = np.maximum(die.min(0)-p[g].max(1), p[g].min(1)-die.max(0))
    assert gap.max(1).min() > .85


def apply(a, sheet, repack):
    stock = a.unpack((PILOT, F))
    # APX's four smaller slotted screws use their own chart. Leave
    # the five adjacent black fittings and all six wheels alone.
    w, b, s, g = stock
    for i, take, edge in heads(s, g, TILE+[136, 16], 4):
        assert len(edge) == 10
        shallow(w, b, i, edge, .744, .034)

    moved = 0
    for node, total, rails in ((PILOT, 113, 64), (INSTRUCTOR, 94, 52)):
        key = node, H
        v, n, t, f = a.unpack(key)
        keep = np.ones(len(f), dtype=bool)
        locked = intercom(v, H)
        assert (locked & (np.linalg.norm(t-SLOT, axis=1) < .001)).sum() == 1
        for i, take, edge in heads(t, f, SLOT, total):
            if locked[i]:
                assert locked[edge].all()
                continue
            assert not locked[edge].any()
            origin = v[edge].mean(0)
            radius = np.linalg.norm(v[edge]-origin, axis=1)
            if abs(abs(abs(origin[0])-355)-68.2625) < .001:
                # The formed shoulders already stand 0.10 mm proud.
                # Use their exact upper perimeter and rolled shading
                # normals. The underside of each slot stays in the map.
                assert len(edge) == 12 and abs(radius-5.84).max() < .001
                assert np.linalg.norm(v[i]-origin-1.15*n[i]) < .001
                if node == PILOT and np.linalg.norm(origin-[423.2625, -462.1026, 324.8874]) < .001:
                    breaker(a, v, edge, origin, n[i], stock)
                    moved += 1
                u, r = (t[edge]-SLOT).T
                patch = edge[np.argsort(np.arctan2(-r, u))][FLAT]
                x, y, z = v[patch].transpose(1, 0, 2)
                assert (np.cross(y-x, z-x)@n[i]).min() > 4.5
                uv = t[patch].astype('float16').astype(float)
                assert np.linalg.det(np.diff(uv, axis=1)).max() < -1000
                f[take[:-2]] = patch
                keep[take[-2:]] = False
            elif len(edge) == 8:
                if abs(radius-3.22).max() < .001:
                    shallow(v, n, i, edge, 1.24, .11)
                else:
                    assert abs(radius-2.92).max() < .001
                    shallow(v, n, i, edge, 1.19)
            else:
                assert abs(radius-(5.84 if len(edge) == 12 else 4.75)).max() < .001
                shallow(v, n, i, edge, 1.15)
        assert (~keep).sum() == 2*rails
        repack(a, key, v, n, t, f, keep)
    assert moved == 1
    a.put((PILOT, F), *stock)
