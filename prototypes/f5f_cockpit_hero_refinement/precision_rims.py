# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Turn the F-2 primary attitude rims and paired RPM and EGT cases, glTF mm.

Use the fitted f2_gauges profiles and the rolled_retainer section from
instruments.py. The dial and glass each have 32 edges. Keep the two
bearings and the whole cone registered to them at either station.
"""
import numpy as np
from generate import SATIN, unit
from turning import solid

# Only the outer shoulder can use fewer samples (28 or 26).
OUTER_COUNT = 32


def section(v, f, centre, low, high, back, front):
    r = np.linalg.norm(v[:, :2]-centre, axis=1)
    z = v[:, 2]
    pick = ((r > low) & (r < high) & (z > back) & (z < front))[f].all(1)
    ids = np.unique(f[pick])
    assert not np.isin(ids, f[~pick]).any()
    return pick, ids


def attitude(v, n, t, f, centre):
    # Preserve the machined OFF-flag slot, keeper, well and stamped
    # face. The split corners on the turned surfaces were faceted.
    pick, ids = section(v, f, centre, 36.64, 40.06, -695.31, -688.93)
    assert pick.sum() == 268
    xy = v[ids, :2]-centre
    r = np.linalg.norm(xy, axis=1)
    z = v[ids, 2]
    well = t[ids, 1] > 180
    wall = abs(r-40.05) < .001
    edge = abs(r-39.23) < .001
    land = ~well & (abs(r-37.70) < .001)
    assert (well | wall | edge | land).all()
    assert (t[f[pick], 1] > 180).all(1).sum() == 70

    # Keep the break into the dark cone. Roll the 0.82 mm outside
    # chamfer into the narrow front land. Fractional wall heights at
    # the slot interpolate the same normals as the unsplit side.
    tilt = np.deg2rad(np.where(edge, 77., 95.))
    profile = np.c_[np.cos(tilt), np.sin(tilt)]
    profile[well] = [-6.20, 1.05]
    w = np.deg2rad(12.)
    blend = ((z[wall]+695.3)/5.54)[:, None]
    profile[wall] = (1-blend)*[1., 0.] + blend*[np.cos(w), np.sin(w)]
    n[ids] = unit(np.c_[unit(xy)*profile[:, :1], profile[:, 1]])


def engine(points, centre, egt):
    # Read the exact axial stack from the fitted case. Fill the missing
    # clock positions on both courses, including the inner glass seat.
    base, face, shoulder, top = np.unique(points[:, 2])
    bore, lip = (23.22, 24.70) if egt else (22.72, 24.60)
    assert abs(base+700) < .001 and abs(face+694.92) < .001
    assert abs(top-face-(1.54 if egt else 2.12)) < .001
    axis = [*centre, 0.]
    roll = [(25.4, base, np.degrees(np.arctan(.03))),
            (25.36, shoulder, np.degrees(np.arctan2(.60, .80))),
            (lip, top, np.degrees(np.arctan2(1., .01)))]
    v, n, t, f = solid([32, OUTER_COUNT, 32], roll, axis, SATIN)
    # Split normals at the turned inside corner. Its straight cone
    # follows the glass rim and reaches the original scale perimeter.
    angle = np.degrees(np.arctan2(lip-bore, face-top))
    p, d, u, g = solid(32, [(lip, top, angle), (bore, face, angle)], axis, SATIN)
    # Reuse all surviving corners at their original float precision.
    patch = np.vstack((v, p))
    delta = np.linalg.norm(patch[:, None]-points[None], axis=2)
    match = delta.min(1) < .001
    assert match[:32].all() and match[-32:].all()
    if OUTER_COUNT == 32:
        assert delta.min(0).max() < .001
    patch[match] = points[delta[match].argmin(1)]
    return np.c_[patch, np.vstack((n, d)), np.vstack((t, u))], np.vstack((f, g+len(v)))


def apply(a, sheet, repack):
    for rear, name in enumerate(('Pilot_Fittings', 'Instructor_Fittings')):
        key = name, 'F2_Finishes'
        v, n, t, f = a.unpack(key)
        attitude(v, n, t, f, (-71 if rear else -130, -197))
        keep = np.ones(len(f), bool)
        parts = [np.c_[v, n, t]]
        faces = []
        start = len(v)
        for egt, y in enumerate((-244, -301) if rear else (-195, -251)):
            for x in ((266, 322) if rear else (242, 297)):
                pick, ids = section(v, f, (x, y), 22.70, 25.41, -700.01, -692.79)
                assert keep[pick].all() and ((t[ids] >= SATIN) & (t[ids] <= [1074, 19])).all()
                keep[pick] = False
                rows, patch = engine(np.unique(v[ids], axis=0), (x, y), egt)
                parts.append(rows)
                faces.append(patch+start)
                start += len(rows)
        runs = a.parts[key]['extras']['source_runs']
        roles = np.repeat(*zip(*runs))
        assert np.all(roles[~keep] == 'SATIN_BLACK_PHENOLIC')
        data = np.vstack(parts)
        repack(a, key, data[:, :3], data[:, 3:6], data[:, 6:], f, keep,
               ('SATIN_BLACK_PHENOLIC', np.vstack(faces)))
