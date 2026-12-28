# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""AJ5 seats on the two pedestals, control wings and QTY CHECK.

Figures 1-25, 1-26 and 1-28 guide the installation. Owner 17 and 19
show the formed edge. The concealed return is an estimate. Use the
same die as rim_stock for the 9.50 mm head and 11.20 mm grommet.
Distances in local glTF millimetres.
"""
import numpy as np

from generate import unit
from quadrants import Batch, F, H, OXIDE, boxes, plate_frame
from rim_stock import SLOT


def locations(cap, rear):
    poles = np.linalg.norm(cap.t-SLOT, axis=1) < .001
    x, y, z = cap.v.T
    row = poles & (abs(abs(x)-68.2625) < .001) & (y < -410) & (z < -590)
    wings = poles & (abs(abs(x)-82) < .001) & (abs(y+544.068) < .002)
    assert row.sum() == 18 and wings.sum() == 2
    for i in np.flatnonzero(row):
        yield i, 'row', np.array([np.sign(x[i]), 0., 0.])
    # The lower wing catches sit against two chamfers. Leave both
    # high intercom heads and the high COMM ANT head on their flats.
    for i in np.flatnonzero(wings):
        yield i, 'wing', np.array([-np.sign(x[i]), 0., 0.])
    for origin, angle, width, length in boxes(rear):
        # Only the pilot QTY CHECK bezel on the right console.
        if origin[0] < 0:
            continue
        frame = plate_frame(angle)
        u, v, w = ((cap.v-origin)@frame).T
        ends = poles & (abs(u) < width/2) & (abs(v) < length/2) & (abs(w-1.15) < .001)
        assert ends.sum() == 2 and max(abs(abs(v[ends])-length/2+6.38)) < .001
        for i in np.flatnonzero(ends):
            yield i, 'end', np.sign(v[i])*frame[:, 1]


def fold(points, axis, direction, up, reach, half, depth):
    # Weld the top boundary to the developed lip. Return both feet
    # inside the sheet. Split normals and charts at the bend.
    m = len(points)
    if m == 6:
        faces = [(0,6,1), (1,6,2), (2,6,3), (3,6,7), (3,7,4), (4,7,5)]
    else:
        assert m == 4
        faces = [(0,4,1), (1,4,2), (2,4,5), (2,5,3)]
    f = np.array(faces)
    feet = np.array([(reach, -half, -depth), (reach, half, -depth)])
    v = np.vstack((points, feet@np.array([axis, direction, up])))
    q = v[f]
    side = unit(np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]))
    n = np.zeros_like(v)
    for j in range(3):
        np.add.at(n, f[:, j], side)
    n = unit(n)
    # Keep a small rolled shoulder above the shadowed return.
    n[:m] = unit(unit(points)+.45*up)
    # Reuse sillwork.ferrule's developed black oxide strip.
    uv = np.c_[68.5+8*(v@direction), 1070-4.6*(v@up)]
    assert (n[f]*side[:, None]).sum(2).min() > .35
    assert np.linalg.det(np.diff(uv[f].astype('float16').astype(float), axis=1)).max() < -1
    return v, n, uv, f


def apply(a, sheet, repack):
    phase = np.deg2rad(np.arange(12)*30-75)
    ring = 5.84*np.c_[np.cos(phase), np.sin(phase)]
    assert np.linalg.norm((ring+np.roll(ring, 1, axis=0))*.5, axis=1).min() > 5.64
    j = np.arange(1, 13)
    fan = np.c_[0*j, j, np.roll(j, -1)]
    for rear, node in enumerate(('Pilot_Panels', 'Instructor_Panels')):
        steel = Batch(a, (node, F))
        cap = Batch(a, (node, H))
        oxide = np.repeat([name == OXIDE for name, _ in steel.runs], [n for _, n in steel.runs])
        changes = 0
        for i, kind, axis in locations(cap, rear):
            # Recover the actual bearing plane and drive angle. Keep
            # the pole, slot, crown height and planar 16 texels/mm die.
            head = (cap.f == i).any(1)
            ids = np.unique(cap.f[head])
            rim = ids[ids != i]
            assert len(rim) == 10 and head.sum() == 10
            origin = cap.v[rim].mean(0)
            up = unit(cap.v[i]-origin)
            assert np.linalg.norm(cap.v[i]-origin-1.15*cap.n[i]) < .001
            axis = unit(axis-up*(axis@up))
            direction = np.cross(up, axis)
            plane = np.array([axis, direction])
            old = (cap.v[rim]-origin)@plane.T
            assert abs(np.linalg.norm(old, axis=1)-4.75).max() < .001
            clock = np.linalg.lstsq(old, cap.t[rim]-SLOT, rcond=None)[0]
            assert abs(old@clock+SLOT-cap.t[rim]).max() < .002
            assert abs(np.linalg.svd(clock, compute_uv=False)-16).max() < .001
            radial = ring@plane
            face = (np.vstack((cap.v[i], origin+radial)),
                    np.vstack((cap.n[i], unit(up+.109*radial))),
                    np.vstack((SLOT, SLOT+ring@clock)), fan)
            cap.replace(head, face, 0)
            if kind != 'end':
                # The old top is 0.16 mm below the head. Retire only
                # its small pressed ear and its reverse-facing strip.
                v = steel.v-origin
                z = v@up
                tab = (np.linalg.norm(v, axis=1) < 8.5) & ((abs(z+.16)<.001) | (abs(z+5.5)<.001))
                cut = tab[steel.f].all(1)
                assert cut.sum() in ((6, 7) if kind == 'row' else (5,))
                assert not np.isin(steel.f[cut], steel.f[~cut]).any()
                assert oxide[cut].all() and steel.keep[cut].all()
                steel.keep[cut] = False

            def press(ids, x, y, reach, half, depth):
                v, n, t, f = fold(radial[ids], x, y, up, reach, half, depth)
                steel.add(OXIDE, (origin+v, n, t, f))

            if kind == 'row':
                # Roll from inside the 2.6225 mm flat through the steel
                # rail to the 1.60 mm backplate behind the 5.50 mm face.
                press(np.arange(6), axis, direction, 3.55, 2.60, 5.66)
            elif kind == 'wing':
                # Each short return ends inside its own bevel.
                press(j[:4], axis, direction, 5.32, 1.50, 1.17)
                s = np.sign(cap.v[i, 0])
                press((j[:4]+int(3*s))%12, s*direction, -s*axis, 5.30, 1.50, 1.08)
            else:
                press(j[:4], axis, direction, 5.28, 1.50, 1.03)
            changes += 1
        assert changes == (20 if rear else 22)
        steel.end()
        cap.end()
