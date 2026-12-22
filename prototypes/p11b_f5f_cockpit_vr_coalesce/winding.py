# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Orient open opaque sheets using first hits on the installed P-11 geometry."""
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'p11_f5f_rear_station_assembled_2seat'))
from instrument_audit import Export


def survey(raw):
    # This export contains both open shells and intentionally back-facing
    # sheet details. Only consider original two-sided, opaque sections.
    import json
    model = Export(raw,read_art=False)
    doc = json.loads(raw[20:20+int.from_bytes(raw[12:16],'little')])
    source = {m['name'] for m in doc['materials'] if m.get('doubleSided')}
    opaque = np.array([p.opaque for p in model.parts])[model.owner]
    ts, owners = model.tri[opaque], model.owner[opaque]
    tree = BVHTree.FromPolygons(ts.reshape(-1,3).tolist(),
        np.arange(len(ts)*3).reshape(-1,3).tolist(), all_triangles=True)
    eligible = np.array([p.material in source for p in model.parts])[owners]
    centers = ts.mean(1)
    normals = np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0])
    eyes = [np.array(base)+offset for base in ((0,0,0),(0,130,1430))
            for offset in ((0,0,0),(0,85,0),(0,-95,-260),(85,-70,-260),
                           (-85,-70,-260),(110,30,-160),(-110,30,-160),
                           (0,-145,0),(0,115,0),(145,15,-135),(-145,15,-135))]
    # Discard parts with no back-facing first hits before probing near edges.
    back = np.zeros(len(ts), bool)
    def hit(ids, origin, rays, result):
        for j in ids:
            if tree.ray_cast(origin,rays[j])[2]==j:
                result[j] = True
    for eye in eyes:
        rays = centers-eye
        facing = np.einsum('ij,ij->i',normals,rays)
        hit(np.flatnonzero(eligible & (facing>0) & ~back), eye, rays, back)
    region = eligible & np.isin(owners, np.unique(owners[back]))
    front = np.zeros(len(ts), bool)
    for eye in eyes:
        facing = np.einsum('ij,ij->i',normals,centers-eye)
        for k in range(3):
            points = .12*centers + .88*ts[:,k]
            hit(np.flatnonzero(region & (facing>0) & ~back), eye, points-eye, back)
    for eye in eyes:
        facing = np.einsum('ij,ij->i',normals,centers-eye)
        for points in [centers]+[.12*centers+.88*ts[:,k] for k in range(3)]:
            hit(np.flatnonzero(back & (facing<0) & ~front), eye, points-eye, front)
    edits = defaultdict(dict)
    for j in np.unique(owners[back]):
        p = model.parts[j]
        ix = owners==j
        assert len(p.faces)==ix.sum() and p.material not in edits[p.node]
        edits[p.node][p.material] = dict(flip=np.flatnonzero((back & ~front)[ix]).tolist(),
                                         both=np.flatnonzero((back & front)[ix]).tolist())
    return dict(sha256=model.hash, eye_mm=[v.tolist() for v in eyes], edits=edits,
                flipped=int((back & ~front).sum()), both=int((back & front).sum()))
