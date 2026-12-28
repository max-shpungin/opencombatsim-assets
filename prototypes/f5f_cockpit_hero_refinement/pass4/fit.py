# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read the actual first opaque hits at rest. Keep the installed hood in the comparison."""
import json
from pathlib import Path
import sys
from collections import Counter
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parents[1]
BATCH=HERE.parent/'p11b_f5f_cockpit_vr_coalesce'
sys.path.insert(0,str(BATCH))
from picking import Cockpit, Export
from stick_fit import measure


import hashlib
from mathutils.bvhtree import BVHTree
from leg_audit import EYES, inspect
import os
controls=os.getenv('OCS_HEEL_GUARD')=='controls'
clean=os.getenv('OCS_HEEL_GUARD')=='clean'
repeat=controls or clean or os.getenv('OCS_HEEL_GUARD')=='u'
archive=HERE/('evidence/p4controls' if controls else 'evidence/p4satin' if clean else 'evidence/p4fix' if repeat else 'evidence/p4')
out=archive/'fit'
out.mkdir(parents=True,exist_ok=True)
A=HERE/'_renders/preserve/GPU-Baseline-250k/forge.glb'
B=HERE/'f5f_2seat.glb' if controls else HERE/'_renders/pass2'/('clean.glb' if clean else 'heelwidth.glb' if repeat else 'fillet.glb')
ref=json.loads((archive/'gpu/01B/record.json').read_bytes())
assert hashlib.sha256(B.read_bytes()).hexdigest()==ref['model']
def save(name,obj):
    (out/(name+'.json')).write_bytes((json.dumps(obj,indent=2)+'\n').encode())

def heads(model):
    rows=[]
    # Transform local RFU millimetres to measured GLB right, up, aft.
    # Unit sphere vs triangles in normalized ellipsoid coordinates. Report
    # a conservative bound on gaps using the smallest semi-axis.
    names=np.array([p.node for p in model.parts])[model.owner]
    for seat in [0,1]:
        for offset in ([0,18] if seat==0 else [0,50,70,85]):
            for i,(part,position,size) in enumerate(ref['front_envelope_rfu_mm']):
                if part=='suit':continue
                center=EYES[seat]+np.array([position[0],position[2]+offset,-position[1]])
                radii=np.array(size)[[0,2,1]]*.5
                low=model.tri.min(1)
                high=model.tri.max(1)
                ids=np.where(((low<center+2.7*radii)&(high>center-2.7*radii)).all(1))[0]
                verts=(model.tri[ids].reshape(-1,3)-center)/radii
                bvh=BVHTree.FromPolygons(verts.tolist(),np.arange(len(verts)).reshape(-1,3).tolist(),all_triangles=True)
                point,_,j,d=bvh.find_nearest((0,0,0))
                rows.append(dict(seat=seat,height=offset,component=i,name=part,nearest=str(names[ids[j]]),
                     normalized=round(d,5),clearance_lower_bound_mm=round((d-1)*min(radii),3) if d>1 else None,
                     center=center.tolist(),semi_axes=radii.tolist()))
    save('head',dict(sha256=model.hash,rows=rows))
    print('Head contacts',[(r['seat'],r['height'],r['component'],r['nearest']) for r in rows if r['normalized']<=1],flush=True)

def test():
    before,after=[Cockpit(path) for path in (A,B)]
    assert before.digest==json.loads((A.parent/'benchmark.json').read_bytes())['baseline']
    assert set(before.chain.values())==set(after.chain.values())
    heads(Export(B.read_bytes(),False))
    changed=('stick_pitch_roll','stick_roll','trim_pitch','trim_roll','radar_search','stick_trigger',
             'weapon_release','nosewheel_steering','pitch_damper_cutoff')
    grip={p+k for p in ('front_','rear_') for k in changed}
    target=np.array([bool(before.chain[k]) for k in before.index])
    rows=[]
    for eye in ((0,0,0),(28,-20,-55),(0,130,1430),(0,215,1430),(80,160,1385)):
        for fitted in (False,True):
            old,new=before.tree(eye,True,fitted),after.tree(eye,True,fitted)
            a_ids,b_ids=set(),set()
            diffs=Counter()
            for ray in before.centers[target]-eye:
                a,b=old(ray),new(ray)
                a_ids.update(a)
                b_ids.update(b)
                if a!=b:
                    # Keep every changed first hit, including non-stick controls.
                    diffs[str((a,b))]+=1
            rows.append(dict(eye_mm=eye,fitted=fitted,rays=int(target.sum()),lost=sorted(a_ids-b_ids),
                             gained=sorted(b_ids-a_ids),changes=sum(diffs.values()),examples=diffs.most_common(3)))
    save('first_hits',dict(sha256=after.digest,source=before.digest,rays=rows))
    reachable={}
    steering={}
    # Inspection eyes on the two sides of the column, including the hidden
    # end and underside, probe each physical switch with the intended hierarchy.
    for seat,prefix in enumerate(('front_','rear_')):
        subset=np.array([any(k.startswith(prefix) and k in grip for k in after.chain[name]) for name in after.index])
        points=after.centers[subset]
        names=after.index[subset]
        for eye in [(0,0,0),(28,-20,-55),(80,30,-45),(140,-45,-95),
                    (-120,-125,-130),(120,-120,-160),(-170,-120,-150),(-206,-204,-124),(206,-204,-124),
                    (0,0,-180),(-155,91,-95),(155,91,-95),(-160,-430,-415),
                    (128,-420,-350),(0,-523,-479),(-150,-572,-405)]:
            here=np.array(eye)+[0,130*seat,1430*seat]
            hit=after.tree(here,True,False)
            if eye in ((0,0,0),(-170,-120,-150)):
                key=prefix+'nosewheel_steering'
                targets=points[[key in after.chain[n] for n in names]]
                original=before.centers[[key in before.chain[n] for n in before.index]]
                old=before.tree(here,True,False)
                item=dict(eye_mm=here.tolist(),rays=len(targets),
                          baseline=sum(key in old(q-here) for q in original),
                          baseline_at_candidate_targets=sum(key in old(q-here) for q in targets),
                          candidate_at_baseline_targets=sum(key in hit(q-here) for q in original),
                          candidate=sum(key in hit(q-here) for q in targets))
                steering.setdefault(key,[]).append(item)
                if eye[0]:
                    assert item['candidate']>0
            for q,name in zip(points,names):
                chain=hit(q-here)
                if chain!=after.chain[name]:
                    continue
                for key in chain:
                    if key in grip and key.startswith(prefix) and key not in reachable:
                        reachable[key]=dict(eye=here.tolist(),target=q.round(3).tolist(),chain=chain)
    report=dict(sha256=after.digest,source=before.digest,rays=rows,reachable=reachable,steering=steering)
    save('picking',report)
    print('Changed first hits:',sum(r['changes'] for r in rows),flush=True)
    assert set(reachable)==grip,grip-set(reachable)
    # Same assumed thigh and shin envelopes as P-11, no physical occupant.
    model=Export(B.read_bytes(),False)
    fits=measure(model)
    save('leg_fit',fits)
    print('Thigh proxy minimum',min(v['thigh']['mm'] for v in fits['cases'].values()))

    save('openings',dict(sha256=model.hash,stations=inspect(model)))

if __name__=='__main__':
    test()
