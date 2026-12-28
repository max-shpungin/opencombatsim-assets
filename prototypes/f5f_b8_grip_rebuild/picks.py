# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read the actual first opaque hits at rest. Keep the installed hood in the comparison."""
import json
from pathlib import Path
import sys
from collections import Counter
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
BATCH=HERE.parent/'p11b_f5f_cockpit_vr_coalesce'
sys.path.insert(0,str(BATCH))
from picking import Cockpit, Export
from stick_fit import measure


def test():
    before,after=[Cockpit(path/'f5f_2seat.glb') for path in (HERE.parent/'f5f_cockpit_polish',HERE)]
    assert before.chain==after.chain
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
                    assert grip.intersection(a+b), (a,b)
                    diffs[str((a,b))]+=1
            rows.append(dict(eye_mm=eye,fitted=fitted,rays=int(target.sum()),lost=sorted(a_ids-b_ids),
                             gained=sorted(b_ids-a_ids),changes=sum(diffs.values()),examples=diffs.most_common(3)))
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
                assert (len(original),len(targets))==(156,176)
                old=before.tree(here,True,False)
                item=dict(eye_mm=here.tolist(),baseline_rays=len(original),rays=len(targets),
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
    (HERE/'picking.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Changed hits involving the sticks:',sum(r['changes'] for r in rows),flush=True)
    assert set(reachable)==grip,grip-set(reachable)
    # Same assumed thigh and shin envelopes as P-11, no physical occupant.
    fits=measure(Export((HERE/'f5f_2seat.glb').read_bytes(),False))
    (HERE/'leg_fit.json').write_text(json.dumps(fits,indent=2)+'\n')
    print('Thigh proxy minimum',min(v['thigh']['mm'] for v in fits['cases'].values()))


if __name__=='__main__':
    test()
