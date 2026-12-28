# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Headless Blender entry point. Verify the packed vertices with the original P-11 BVH probes."""
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from winding import survey
OLD = HERE.parent / 'p11_f5f_rear_station_assembled_2seat'
sys.path.insert(0, str(OLD))
from verify_eyes import measure, scene
from verify_enclosure import moving_parts, poses, rigid, placed, touch_only, CHAINS, PILOT, AFT, LIMIT
from seams import trace_closures, SEAM_PARTS


def sweep(raw):
    # The original verifier expects an ignored pre-export log. Re-run its
    # probes from the two real files instead, with no edits to the original.
    _, _, _, _, triangles, owners, _ = scene(raw)
    bodies, operators = moving_parts(raw, triangles, owners)
    handles = {k:list(poses(*part)) for k,part in operators.items()}
    angles = sorted({0., .02, .1, .5, *range(1, LIMIT+1)})
    parts = {}
    clear = internal = opposite = 0
    for chain in CHAINS:
        for angle in angles:
            batch = {}
            for name in chain:
                verts = placed(rigid(name, angle), bodies[name]).reshape(-1,3)
                faces = np.arange(len(verts)).reshape(-1,3)
                tree = BVHTree.FromPolygons(verts.tolist(), faces.tolist(), all_triangles=True)
                for other in batch.values():
                    assert not tree.overlap(other)
                    internal += 1
                batch[name] = tree
            for samples in handles.values():
                for _, handle in samples:
                    assert all(not t.overlap(handle) for t in batch.values())
                    clear += 1
            parts[chain[-1], angle] = batch
    for front in angles:
        for rear in angles:
            for n,u in parts[PILOT,front].items():
                for m,v in parts[AFT,rear].items():
                    hits = u.overlap(v)
                    if hits and (front,rear,n,m) == (0,0,PILOT,AFT):
                        touch_only(bodies[n],bodies[m],hits)
                    else:
                        assert not hits, (front,rear,n,m)
            opposite += 1
    assert clear == 7728 and opposite == 1764
    return dict(handle_pairs=clear, link_pairs=internal, opposing_hoods=opposite, degrees=angles)


def seals(raw):
    _,_,_,_,tri,owners,_ = scene(raw)
    end = 20 + int.from_bytes(raw[12:16],'little')
    doc = json.loads(raw[20:end])
    # Only opaque triangles on the original structural nodes may block a probe.
    fixed = set(SEAM_PARTS) | {'Pilot_Panels','Pilot_Fittings','Instructor_Panels','Instructor_Fittings',
                               'E3_RubberHood'}
    mask = []
    def visit(i):
        node = doc['nodes'][i]
        if 'mesh' in node:
            for p in doc['meshes'][node['mesh']]['primitives']:
                m = doc['materials'][p['material']]
                keep = node['name'] in fixed and m.get('alphaMode') != 'BLEND'
                mask.extend([keep]*(doc['accessors'][p['indices']]['count']//3))
        for j in node.get('children', []):
            visit(j)
    for i in doc['scenes'][doc['scene']]['nodes']:
        visit(i)
    assert len(mask) == len(owners)
    verts = tri[mask].reshape(-1,3)
    faces = np.arange(len(verts)).reshape(-1,3)
    return trace_closures(BVHTree.FromPolygons(verts.tolist(), faces.tolist(), all_triangles=True))


if __name__ == '__main__':
    target = HERE/'f5f_2seat.glb'
    out = HERE/'_renders'
    out.mkdir(exist_ok=True)
    orientation = survey((OLD/target.name).read_bytes())
    (out/'orientation.json').write_text(json.dumps(orientation))
    print('Opaque orientation', orientation['flipped'], orientation['both'], flush=True)
    subprocess.run(['python','-B',str(HERE/'pack.py')], check=True)
    measure(target, output=out/'eyes.json')
    eyes = json.loads((out/'eyes.json').read_bytes())
    raw = target.read_bytes()
    report = dict(sha256=sha256(raw).hexdigest(), clearance=sweep(raw), seals=seals(raw))
    report['orientation'] = {k:v for k,v in orientation.items() if k!='edits'}
    assert report['seals'] == seals((OLD/target.name).read_bytes())
    for field in ('quality','sight','crown_mm','pad_mm','sweep','upper_dials'):
        report[field] = eyes[field]
    (HERE/'fit.json').write_text(json.dumps(report, indent=2)+'\n')
    print('Handle and seal checks:', report['clearance'], sum(report['seals'].values()))
