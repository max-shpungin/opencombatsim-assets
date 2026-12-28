# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Recover the machined slide fits from the approved two-seat assembly.

The reduction of a ring can leave every retained vertex at the nominal
radius while a new chord cuts across the shaft. Restore both contact
surfaces, including the rim at the far end of travel. All distances in mm.
"""
import numpy as np

STEEL = 'CADMIUM_CHROMATE_STEEL'


def _section(rows, faces, center, radius, lo, hi, rim):
    # Axes of the pull handles are local Y. Fixed panels use glTF Z.
    xyz = rows[:, :3] - center
    if center == (0, 0, 0):
        xyz = xyz[:, [0, 2, 1]]
    r = np.hypot(xyz[:, 0], xyz[:, 1])
    z = xyz[:, 2]
    inside = (r < radius + .001) & (z > lo - .001) & (z < hi + .001)
    body = inside[faces].all(1)
    edges = {}
    if rim:
        ring = (np.abs(r - radius) < .001) & (np.abs(z - hi) < .001)
        for j in np.flatnonzero(~body & (ring[faces].sum(1) == 2)):
            face = np.roll(faces[j], -np.argmin(ring[faces[j]]))
            start, end = (tuple(rows[i, :3]) for i in face[1:])
            assert start not in edges
            edges[start] = (end, face, j)
    return body, edges


def _restore(a, source, repack, name, fits):
    key = (name, 'F2_Finishes')
    runs = a.parts[key]['extras']['source_runs']

    def read(part):
        v, n, t, f = part.unpack(key)
        lengths = [size for _, size in part.parts[key]['extras']['source_runs']]
        return np.column_stack((v, n, t)), np.split(f, np.cumsum(lengths)[:-1])

    current, groups = read(a)
    original, old_groups = read(source)
    assert [r[0] for r in runs] == [r[0] for r in source.parts[key]['extras']['source_runs']]
    extra = []
    for material, center, radius, lo, hi, count, rim in fits:
        i, = [i for i, r in enumerate(runs) if r[0] == material]
        f, old = groups[i], old_groups[i]
        section = center, radius, lo, hi, rim
        drop, boundary = _section(current, f, *section)
        body, full = _section(original, old, *section)
        assert body.sum() == count and 0 < drop.sum() <= count
        assert len(full) == rim and set(boundary) <= set(full)
        assert (not rim or len(boundary) >= 3) and set(boundary) == {q[0] for q in boundary.values()}
        # Keep the reduced outer shoulder. Split just its edges along the
        # original rim. Each strip triangle retains its original paint cell,
        # split normals, and winding. No new chart or open seam.
        patch = []
        uncut = 0
        for start, (end, face, j) in boundary.items():
            if full[start][0] == end:
                uncut += 1
                continue
            drop[j] = True
            for _ in range(rim):
                start, src, _ = full[start]
                corner = current[face[0]].copy()
                corner[6:] = original[src[0], 6:]
                patch.append([len(current) + len(original) + len(extra),
                              len(current) + src[1], len(current) + src[2]])
                extra.append(corner)
                if start == end:
                    break
            else:
                raise ValueError(f'Broken {name} bearing rim')
        assert len(patch) + uncut == rim
        groups[i] = np.vstack((f[~drop], len(current) + old[body],
                               np.asarray(patch, dtype=int).reshape(-1, 3)))
        runs[i][1] = len(groups[i])

    rows = np.vstack((current, original, np.asarray(extra).reshape(-1, 8)))
    faces = np.vstack(groups)
    repack(a, key, rows[:, :3], rows[:, 3:6], rows[:, 6:], faces, np.ones(len(faces), bool))


def apply(a, sheet, repack):
    from finish import approved
    source = approved()
    # Material, local origin, radial limit, near/far cut, original face
    # count, number of outer seam edges. No other handle or lens is refit.
    _restore(a, source, repack, 'alternate_gear_handle', [
        (STEEL, (0, 0, 0), 3.6, -13.57, 7.4, 66, 0)])
    _restore(a, source, repack, 'Pilot_Fittings', [
        ('Parkerized steel', (-302, -213, -685), 5.32, -15., 0., 32, 16)])
    for panel, pull, center in (
            ('Pilot_Panels', 'canopy_jettison_handle', (319, -504, -675.2)),
            ('Instructor_Panels', 'canopy_jettison', (321, -482.5, -675.2))):
        _restore(a, source, repack, pull, [
            (STEEL, (0, 0, 0), 5.35, -10.91, 11.95, 98, 20)])
        _restore(a, source, repack, panel, [
            (STEEL, center, 1.94, -11.8, 2., 28, 0),
            ('Graphite', center, 5.67, -4.7, 3.84, 40, 20)])


def verify(model):
    """Probe 15 exported joints using analytic strokes, independent of input."""
    import travel5  # Register the P-11 audit modules in Blender.
    from motion_audit import close_bearings
    controls = {n['extras']['ocs_control_id']: n['name'] for n in model.nodes
                if 'ocs_control_id' in n.get('extras', {})}
    data = {}

    def add(control, stroke, owner=None, tilted=False):
        rest = model.transforms[controls[owner or control]]
        end = rest.copy()
        axis = rest[:3, 1] if tilted else np.array([0., 0., 1.])
        end[:3, 3] += axis * stroke * .001
        data[control] = dict(values=[0., 1.], frames=[q.T.ravel().tolist() for q in (rest, end)])

    add('alternate_gear_handle', 10.)
    for prefix in ('', 'rear_'):
        add(prefix + 'drag_chute_handle', 12.)
        for side in 'nlr':
            add(prefix + 'gear_down_test_' + side, -2.2, prefix + 'gear_down_lamp_' + side)
        add(prefix + 'arresting_hook_btn', -4.)
        add(prefix + 'canopy_jettison' + ('' if prefix else '_handle'), 9.)
        add(prefix + 'rudder_pedal_adjust', 10., tilted=True)
    result = close_bearings(model, data)
    assert len(result) == 15 and result.keys() == data.keys()
    return result
