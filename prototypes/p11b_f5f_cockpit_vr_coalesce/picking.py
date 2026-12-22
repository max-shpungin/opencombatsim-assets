# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Compare physical first hits through transparent glazing at both P-UE1 eyes in Blender."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'p11_f5f_rear_station_assembled_2seat'
sys.path.insert(0,str(OLD))
from instrument_audit import Export


class Cockpit:
    def __init__(self, path):
        raw = path.read_bytes()
        doc = json.loads(raw[20:20+int.from_bytes(raw[12:16],'little')])
        model = Export(raw,False)
        self.digest = model.hash
        self.opaque = np.array([p.opaque for p in model.parts])[model.owner]
        self.tri = model.tri[self.opaque]
        two = {m['name'] for m in doc['materials'] if m.get('doubleSided')}
        parts = model.owner[self.opaque]
        self.two = np.array([p.material in two for p in model.parts])[parts]
        names = [p.node for p in model.parts]
        self.index = np.asarray(names)[parts]
        self.chain = {}
        def walk(i, ids):
            n = model.nodes[i]
            cid = n.get('extras',{}).get('ocs_control_id')
            ids = (cid,)+ids if cid else ids
            self.chain[n['name']] = ids
            for j in n.get('children',[]):
                walk(j,ids)
        for i in doc['scenes'][doc['scene']]['nodes']:
            walk(i,())
        self.centers = self.tri.mean(1)
        self.normals = np.cross(self.tri[:,1]-self.tri[:,0], self.tri[:,2]-self.tri[:,0])

    def tree(self,eye,cull):
        mask = self.two | (np.einsum('ij,ij->i',self.normals,self.centers-eye)<0) if cull else slice(None)
        names = self.index[mask]
        v = self.tri[mask].reshape(-1,3)
        bvh = BVHTree.FromPolygons(v.tolist(),np.arange(len(v)).reshape(-1,3).tolist(),all_triangles=True)
        def hit(direction):
            index = bvh.ray_cast(eye,direction)[2]
            return self.chain[names[index]] if index is not None else ()
        return hit


def compare():
    src, dst = [Cockpit(d/'f5f_2seat.glb') for d in (OLD,HERE)]
    report = dict(sha256=dst.digest,baseline=src.digest,samples=[])
    # Aim at actual face centroids on controls, never through a closer opaque
    # part. No FOV mask. Includes console directions and labels off-screen.
    target = np.array([bool(src.chain[name]) for name in src.index])
    for eye in ((0,0,0),(28,-20,-55),(0,130,1430),(0,215,1430),(80,160,1385)):
        for cull in (False, True):
            before = src.tree(eye,cull)
            after = dst.tree(eye,cull)
            changes = Counter()
            reached = [set(),set()]
            count = 0
            for ray in src.centers[target]-eye:
                a,b = before(ray),after(ray)
                reached[0].update(a)
                reached[1].update(b)
                count += bool(a)
                if a!=b:
                    changes[str((a,b))] += 1
            row = dict(eye_mm=eye,backface_cull=cull,aimed=int(target.sum()),control_hits=count,
                       baseline_ids=len(reached[0]),candidate_ids=len(reached[1]),
                       lost=sorted(reached[0]-reached[1]),gained=sorted(reached[1]-reached[0]),
                       changed_first_control=sum(changes.values()),examples=changes.most_common(5))
            print(row,flush=True)
            report['samples'].append(row)
    (HERE/'picking.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    compare()
