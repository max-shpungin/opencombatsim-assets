# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only checks for both F-2 throttle and console installations.

blender -b --factory-startup --python-exit-code 1 -P quadrant_travel.py -- f5f_2seat.glb

Additional samples for travel5.py. Test the actual GLB surfaces against
their host castings in glTF world millimetres. No runtime measurements,
continuous collision prediction or claims about the rest of the cockpit.
"""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / 'p11_f5f_rear_station_assembled_2seat')]
from hotas_checks import Flight
from instrument_audit import Export
from trim_checks import bvh
from layout import decode


FRAMES = ('Pilot_Panels', 'Instructor_Panels')
FINISH = 'F2_Finishes'
GRIP = ('speed_brake_switch', 'flap_thumb_switch', 'microphone_button',
        'chaff_flare_release_button', 'sight_cage_button')
DECK = ('radar_acq_btn', 'radar_elev_wheel', 'flap_lever')


def geometry(a, keys):
    """Inspect each packed instance, including seams after half UV conversion."""
    def area(p):
        u, v, w = p.transpose(1, 0, 2)
        u, v = u-w, v-w
        return u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]

    count = 0
    for key in sorted(keys):
        v, n, uv, f = a.unpack(key)
        p = v[f]
        cross = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
        length = np.linalg.norm(cross, axis=1)
        facing = np.sum(cross[:, None] * n[f], axis=2)
        texels = uv[f]
        half = texels.astype('float16').astype(float)
        ok = ((length >= .0001) & (facing.min(1) > .001*length)
              & (area(texels)*area(half) > 0))
        assert ok.all(), (key, 'area, corner normal or UV polarity', np.where(~ok)[0][:5])
        runs = a.parts[key]['extras']['source_runs']
        assert sum(row[1] for row in runs) == len(f), key
        count += len(f)
    print('Geometry clear', len(keys), 'instances,', count, 'triangles')


def check(key, body, poses, fixed):
    for j, pose in enumerate(poses):
        moved = Flight.move(body, pose)
        hits = bvh(moved).overlap(fixed)
        if hits:
            face, obstruction = hits[0]
            raise AssertionError((key, 'pose', j, 'moving', face, 'fixed', obstruction,
                                  'moving centroid mm', moved[face].mean(0).round(3)))
    return len(poses)


def path(r, prefix, role):
    key = prefix+role
    e = r.extras[key]
    if role == 'speed_brake_switch':
        assert e['ocs_axis_frame'] == 'glTF' and e['ocs_axis'] == 'y'
        return r.sweep(key, 25, 1, 12., -6.)
    if role == 'flap_thumb_switch':
        assert e['ocs_travel_mm'] == 8.4 and e['ocs_rail_deg'] == -16.
        half = np.array([0., 4.2*np.tan(np.radians(16.)), 4.2])
        return r.sweep(key, 25, stroke=-2*half, offset=half)
    if role in ('flap_lever', 'radar_elev_wheel'):
        assert e['ocs_axis'] == 'x'
        # Combine the original 25 positions with P11's denser signed sweep.
        count, span = (161, -80.) if role == 'flap_lever' else (181, 180.)
        coarse = r.sweep(key, 25, 0, span, -span/2)
        dense = r.sweep(key, count, 0, span, -span/2)
        return dense + [pose for i, pose in enumerate(coarse) if i*(count-1) % 24]
    assert e['ocs_travel_mm'] == -1.8
    cage = role == 'sight_cage_button'
    assert e['ocs_axis'] == ('y' if cage else 'x')
    return r.sweep(key, 25, stroke=(0., 0., 1.8) if cage else (-1.8, 0., 0.))


def station(r, seat, panel, keys):
    prefix = 'rear_' if seat else ''
    stem = 'rear_throttle_' if seat else 'front_throttle_'
    host = stem+'r'
    grip = bvh(r.xyz(host))
    envelope = []
    controls = 0
    for role in GRIP + DECK:
        key = prefix+role
        keys.add((r.name[key], FINISH))
        poses = path(r, prefix, role)
        body = r.xyz(key)
        controls += check(key, body, poses, grip if role in GRIP else panel)
        if role in GRIP:
            assert r.parent[r.name[key]] == r.name[host]
            envelope.extend(r.move(body, poses[i]) for i in (0, 12, 24))

    # Include the ends and midpoints of all five grip strokes. Keep the
    # original shaft and trunnion checks in travel5.py, below this cut.
    positions = 0
    for side in 'lr':
        key = stem+side
        keys.add((r.name[key], FINISH))
        body = r.xyz(key)
        if side == 'r':
            body = np.concatenate([body, *envelope])
        upper = body[body[:, :, 1].max(1) > r.center(key)[1]+17.]
        assert len(upper), key
        positions += check(key, upper, r.sweep(key, 59, 0, -58., 29.), panel)
    print(FRAMES[seat], 'clear', controls, 'control poses,', positions, 'lever poses')


def switches(a, r, panels, keys):
    # Inspect every instance of this shared MS24523 stream. Some rear or
    # compatibility bindings use a parent transform. Export resolves it.
    stream = a.parts['pitch_damper_sw', FINISH]['indices']
    toggles = {node for (node, mat), p in a.parts.items()
               if mat == FINISH and p['indices'] == stream}
    assert len(toggles) == 55, len(toggles)
    ids = {node: key for key, node in r.name.items()}
    total = 0
    for node in sorted(toggles):
        keys.add((node, FINISH))
        key = ids[node]
        e = r.extras[key]
        axis = 'xzy'.index(e['ocs_axis'])
        span = int(e['ocs_range_deg'])
        assert span in (24, 34) and e['ocs_control_kind'].startswith('toggle_'), key
        poses = r.sweep(key, span+1, axis, span, -span/2)
        origin = r.center(key)
        # The nearest installed panel resolves the physical host even
        # when a forward command is an alias of the rear switch.
        gaps = [tree.find_nearest(origin)[-1] for tree in panels]
        seat = int(np.argmin(gaps))
        assert min(gaps) < 10. < max(gaps), (key, gaps)
        total += check(key, r.xyz(key), poses, panels[seat])
    print('Bare toggle levers clear', len(toggles), 'instances,', total, 'poses')


def main(path):
    raw = path.read_bytes()
    a = decode(raw)
    r = Flight(Export(raw, read_art=False), None)
    print(path, r.m.hash, flush=True)
    keys = {('radar_range_knob', FINISH)}
    panels = []
    for i, name in enumerate(FRAMES):
        keys.update((name, m) for m in (FINISH, 'F2_hardware_Paint_PBR'))
        panel = r.m.tri[r.tags == name]
        assert len(panel), name
        panels.append(bvh(panel))
        station(r, i, panels[i], keys)
    switches(a, r, panels, keys)
    geometry(a, keys)


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
