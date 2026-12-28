# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify the frozen third revision, retained prior views and both owner approvals."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((HERE/name).read_bytes())


def verify(packet=None):
    record=read('production_review.json')
    index=read('sections.json')
    assert record['task_id']=='f5f-cockpit-hero-refinement'
    assert record['passes']==3 and record['decision']=='pending'
    assert len(record['pass_approvals'])==2
    assert index['candidate_sha256']==index['geometry']['sha256']==digest(HERE/'f5f_2seat.glb')
    assert index['candidate_sha256']==record['sha256']['f5f_2seat.glb']
    for name,h in record['sha256'].items():
        assert h==digest(HERE/name),name
    for name,h in index['source_sha256'].items():
        assert h==digest(HERE/name),name
    all_views={}
    for i,entry in enumerate(record['pass_approvals'],1):
        previous=read(f'pass{i}.json')
        assert record['sha256'][f'pass{i}.json']==digest(HERE/f'pass{i}.json')
        assert entry['decision']=='approved' and entry['pass']==i and entry['owner']=='Max'
        assert entry['candidate_sha256']==previous['candidate_sha256']
        assert entry['ue_captures']==previous['ue_captures']
        all_views.update(previous['ue_captures'])
    returned=read('pass3.json')
    assert index['approved_sha256']==previous['candidate_sha256']==returned['before_sha256']
    assert index['comparison_source_sha256']==returned['candidate_sha256']
    assert record['sha256']['pass3.json']==digest(HERE/'pass3.json')
    assert record['sha256']['sections.json']==digest(HERE/'sections.json')
    all_views.update(returned['ue_captures'])
    run,old=index['run'],index['comparison']
    assert set(index['frames'])==set(run['frames']) and len(index['frames'])==209
    assert set(index['comparison_sha256'])==set(old['frames']) and len(old['frames'])==28
    assert index['imports']['study']['sha256']==index['candidate_sha256']
    assert index['imports']['match']['sha256']==index['comparison_source_sha256']
    for scene in (old,run):
        for k in ['engine','exposure','materials','index_lights','sun','front_envelope_rfu_mm']:
            assert scene[k]==run[k]
        for k,v in scene['states'].items():
            assert run['states'][k]==v
    for key,row in old['frames'].items():
        assert key.startswith('match_') and row==run['frames']['study_'+key[6:]],key
    assert index['bindings']==456 and run['materials']['lamps']==110
    assert not index['travel']['conflicts']
    assert index['geometry']['quality']['triangles']==index['sdk']['total_triangles']<=250000
    seen=index['frames']|index['comparison_sha256']
    for key,h in seen.items():
        all_views[f'evidence/sections/{key}.png']=h
    assert set(record['ue_captures'])==all_views.keys()
    for path,h in all_views.items():
        assert record['sha256'][path]==h,path
    assert len(index['packet']['sources'])==48
    for key,h in index['packet']['sources'].items():
        assert seen[key]==h,key
        if key.startswith('match_'):
            assert 'study_'+key[6:] in index['packet']['sources']
    if packet:
        assert packet.name==index['packet']['name']
        assert digest(packet)==index['packet']['sha256']
        assert packet.stat().st_size==index['packet']['bytes']
    print('Verified both approvals,',len(all_views),'UE frames, 28 paired poses,',
          'packet bytes and sources' if packet else 'packet sources',index['candidate_sha256'])


if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else None)
