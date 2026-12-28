# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check the assembled revision and, optionally, both copies of the portable handoff."""
import base64
from pathlib import Path
import sys

from verify_sections import HERE, digest, read
import json


def embedded(path):
    payload=path.read_bytes().split(b'id="ocs-review-payload" type="application/json">',1)[1].split(b'</script>',1)[0]
    entry,=[v[0] for v in json.loads(payload).values() if isinstance(v,list) and len(v)==1 and
            isinstance(v[0],dict) and 'b64' in v[0] and 'triangles' in v[0]]
    return base64.b64decode(entry['b64'],validate=True)


def verify(folder=None):
    index=read('detail_review.json')
    baseline=read('sections.json')
    record=read('production_review.json')
    goal=index['candidate_sha256']
    assert goal==index['geometry']['sha256']==index['imports']['study']['sha256']
    assert goal==record['sha256']['f5f_2seat.glb']==digest(HERE/'f5f_2seat.glb')
    assert index['comparison_source_sha256']==baseline['candidate_sha256']
    assert digest(HERE/'sections.json')=='2e426c38578bf8772c3b28adfbad69edfbb2478a125378b46984c9f60c0c9347'
    assert len(record['pass_approvals'])==2
    all_views={}
    for i,entry in enumerate(record['pass_approvals'],1):
        previous=read(f'pass{i}.json')
        assert entry['decision']=='approved' and entry['pass']==i and entry['owner']=='Max'
        assert entry['candidate_sha256']==previous['candidate_sha256']
        assert entry['ue_captures']==previous['ue_captures']
        all_views.update(previous['ue_captures'])
    returned=read('pass3.json')
    assert index['approved_sha256']==previous['candidate_sha256']==returned['before_sha256']
    assert baseline['comparison_source_sha256']==returned['candidate_sha256']
    all_views.update(returned['ue_captures'])
    for k,h in (baseline['frames']|baseline['comparison_sha256']).items():
        all_views[f'evidence/sections/{k}.png']=h
    extra=index['oblique']
    a,b=extra['runs']['foot3'],extra['runs']['foot4']
    assert extra['models']=={'foot3':baseline['candidate_sha256'],'foot4':goal}
    assert a['states']==b['states'] and len(a['frames'])==len(b['frames'])==6
    assert extra['frames'].keys()==(a['frames']|b['frames']).keys()
    for key,row in a['frames'].items():
        assert b['frames'][key.replace('foot3_', 'foot4_')]==row
    for k,h in (index['frames']|extra['frames']).items():
        all_views[f'evidence/detail/{k}.png']=h
    assert set(record['ue_captures'])==all_views.keys()
    assert all(record['sha256'][path]==h for path,h in all_views.items())
    for name,h in (record['sha256']|index['source_sha256']).items():
        assert h==digest(HERE/name),name
    for k in ('frames','states','engine','exposure','materials','index_lights','sun','front_envelope_rfu_mm'):
        assert index['run'][k]==baseline['run'][k],k
    assert len(index['frames'])==209 and index['frames'].keys()==index['run']['frames'].keys()
    assert index['bindings']==456 and index['run']['materials']['lamps']==110
    assert not index['travel']['conflicts'] and not index['imports']['study']['errors']
    assert index['geometry']['quality']['triangles']==index['sdk']['total_triangles']<=250000
    assert index['sdk']['primitive_count']<=800 and index['sdk']['static_primitive_count']<=96
    assert index['sdk']['material_count']<=24
    sources=index['packet']['sources']
    for k,h in sources.items():
        if 'Down' in k:
            assert extra['frames'][k.replace('prev_','foot3_').replace('study_','foot4_')]==h
        elif k.startswith('prev_'):
            frame='study_'+k[5:]
            assert frame in sources and baseline['frames'][frame]==h
        else:
            assert index['frames'][k]==h
    if folder:
        for kind in ('packet','portable'):
            artifact=index[kind]
            file=folder/artifact['name']
            assert digest(file)==artifact['sha256'] and file.stat().st_size==artifact['bytes'],kind
        assert embedded(file)==(HERE/'f5f_2seat.glb').read_bytes()
        assert digest(folder/'review_packet.html')==digest(file)
    print('Verified both approvals,',len(all_views),'UE views,',len(sources),'page sources,',
          'PDF and embedded model in Drive,' if folder else 'local evidence,',goal)


if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else None)
