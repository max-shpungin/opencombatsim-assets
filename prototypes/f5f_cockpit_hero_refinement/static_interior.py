# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Probe buried surfaces between rigid fittings after the local rebuilds.

Keep every surviving triangle and its corner attributes unchanged. Use
only one-sided, opaque static faces as blockers. Neither seat, moving
controls, canopies nor transparent stock participate in this test.
"""
import json
import pickle
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import backs


def static_stock(a):
    data = backs.shell(a, backs.STATIC)
    # Leave the working bearings intact, even deep inside the structure.
    from check_pass3 import Export
    model = Export(a.encode(), read_art=False)
    journals = []
    for node in model.nodes:
        cid = node.get('extras', {}).get('ocs_control_id', '')
        if 'rudder_pedal_' in cid:
            size = [111, 15, 15]
        elif cid.endswith('flap_lever'):
            size = [18, 15, 15]
        elif cid.endswith('_guard'):
            size = [33 if 'chart' in cid else 16, 8, 8]
        elif cid.endswith('emer_all_jett_btn'):
            size = [19, 19, 19]
        else:
            continue
        center = model.transforms[node['name']][:3, 3]*1000
        journals.append((center-size, center+size))

    for key, (tri, valid) in data.items():
        if key.startswith('Intercockpit_Bulkhead:'):
            valid[:] = False
        if not valid.any():
            continue
        low, high = tri.min(1), tri.max(1)
        def preserve(lo, hi):
            valid[((low < hi) & (high > lo)).all(1)] = False
        for lo, hi in journals:
            preserve(lo, hi)
        # Keep the reshaped hood, leg well and linkage areas intact.
        for offset in backs.STATIONS:
            preserve(offset+[-555, -526, -710], offset+[-380, -295, -550])
            preserve(offset+[-112, -490, -820], offset+[112, -340, -560])
    return data


def origins(a):
    import visibility
    frames = json.loads(backs.PRIOR.read_bytes())['run']['frames']
    installed = np.array([f['eye_rfu_mm'] for f in frames.values()])[:, [0, 2, 1]]*[1, 1, -1]
    poses = np.array([v[:3] for v, _ in visibility.perspectives(backs.STATIC[0])])
    return np.unique(np.vstack((backs.interior(), backs.extra_origins(a), installed, poses)), axis=0)


def propose(data, env):
    from mathutils import Vector
    tree = backs.tree(np.vstack([t for t, _ in data.values()]))
    spread = backs.sphere(44)
    directions = [Vector(d) for d in spread]
    eyes = [Vector(p) for p in env]
    active = {k: np.zeros(len(t), bool) for k, (t, _) in data.items()}
    for key, (tri, valid) in data.items():
        if not valid.any():
            continue
        normals = backs.normals(tri)
        centers = tri.mean(1)
        for i in np.flatnonzero(valid):
            n = normals[i]
            c = centers[i]
            o = Vector(c)
            if backs.blocker(tree, o, Vector(n), 181.) >= 180:
                continue
            rays = [directions[j] for j in np.flatnonzero(spread@n > .32)]
            if not backs.blocked(tree, o, rays, 302.):
                continue
            here = np.flatnonzero((env-c)@n > -.01)
            close = here[np.argsort(np.sum((env[here]-c)**2, axis=1))[:16]]
            nearest = [eyes[j] for j in close]
            if all(backs.testview(tree, Vector(p), nearest) for p in backs.points(tri[i])):
                active[key][i] = True
    # Remove all proposals from the occluding mesh simultaneously. An
    # exposed point on a face or its corners vetoes the entire triangle.
    backs.certify(data, active, backs.interior())
    backs.certify(data, active, env)
    return {k: np.flatnonzero(q).tolist() for k, q in active.items() if q.any()}


def apply(a, sheet, repack):
    import visibility
    data = static_stock(a)
    env = origins(a)
    cmd = ['blender', '-b', '--factory-startup', '-t', '2',
           '--python-exit-code', '1', '-P', str(Path(__file__).resolve())]
    raw = subprocess.check_output(cmd, input=pickle.dumps((data, env)))
    rows = json.loads(raw.split(b'HIDDEN=')[1].splitlines()[0])
    report = visibility.confirm(data, rows, backs.STATIC)
    for k, i, *_ in report['exposed']:
        rows[k].remove(i)
    for k, ids in rows.items():
        if not ids:
            continue
        key = tuple(k.split(':'))
        v, n, t, f = a.unpack(key)
        keep = np.ones(len(f), bool)
        assert data[k][1][ids].all()
        keep[ids] = False
        assert keep.any()
        repack(a, key, v, n, t, f, keep)
    print('Static interior', sum(map(len, rows.values())), 'faces,',
          len(env), 'origins,', report['views'], 'frusta', flush=True)


if __name__ == '__main__':
    print('HIDDEN='+json.dumps(propose(*pickle.load(sys.stdin.buffer))))
