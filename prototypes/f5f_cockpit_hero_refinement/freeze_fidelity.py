# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Freeze both installed stations and matched R4 witnesses for Pass 3.
The study stays in scratch until decision. Never overwrite another review.
The delivery manifest and the human decisions remain separate records.
"""
from pathlib import Path
import sys
import math
from PIL import Image
from freeze_installation import (HERE, OUT, BASE, BUILDER, R4_INDEX, R4, registered, check_import,
                                 digest, read, write, embedded, stage as original_stage)
import witness

NAME='fidelity'
INDEX=NAME+'_review.json'
ARCHIVE=HERE/'evidence'/NAME
R5='40ee0ac6728855ccf7d441a10bd3d78a7fca8b5c2a13af53ef52f8db227cb2bf'
PREVIOUS='4b13529073706f5fa9b80daa7786d264df455f5c0471b369b927dc2c87438499'


def integrity(index):
    goal=index['candidate_sha256']
    assert goal not in (R4,R5)
    assert all(digest(HERE/k)==v for k,v in index['source_sha256'].items())
    assert digest(HERE/'installation_review.json')==PREVIOUS
    assert digest(BASE)==index['comparison_index_sha256']==R4_INDEX
    assert goal==index['geometry']['sha256']==index['mechanisms']['sha256']
    assert goal==index['drums']['sha256']==index['supports']['sha256']
    assert not index['supports']['failures'] and not index['mechanisms']['conflicts']
    assert sum(index['supports']['parts'].values())>0
    assert len(index['drums']['regulator'])==6
    assert len(index['drums']['downlock'])==2
    for note in index['drums']['downlock'].values():
        assert note['fixed_hits']==0 and note['fixed_poses']==19 and abs(note['end_gap_mm']-.19)<.001
    assert len(index['drums']['close_bearings'])==15
    assert len(index['drums']['rotary_and_axial'])==64
    assert len(index['supports']['body_samples'])==5
    assert len(index['drums']['acquisition'])==8
    assert index['sdk']['total_triangles']==index['mechanisms']['triangles']<=250000
    assert index['sdk']['material_count']<=24
    assert len(index['imports']['study']['bindings'])==456
    assert len(index['imports']['study']['instrument_seats'])==178
    assert len(index['runs']['fit5']['isolated_lamps'])==110
    assert set(index['frames'])==set(index['run']['frames'])
    assert digest(BUILDER)==index['portable']['builder_sha256']
    assert index['portable']['bytes']<=20*1024**2
    assert len(index['frames'])==465+sum(len(q.split())*2 for q in witness.plan(False).values())
    assert len(index['frames'])==len(index['comparison_frames'])+215
    for name,reported in index['imports'].items():
        assert reported['sha256']==goal and not reported['errors'],name
        assert reported==index['imports']['study']
    assert set(index['imports'])=={'study','foot4','proof','survey','fit5','seams'}
    for key,pose in index['run']['frames'].items():
        assert pose['state'] in index['run']['states']
        assert key.startswith(pose['source_run']+'_')
    for tag,level in [('firstStop',0),('lastStop',1),('centerStroke',.5)]:
        state=index['runs']['seams']['states'][tag]
        assert state['normalized_stroke']==level and len(state['signed_motion'])==8
        assert len(state['press_delta_mm'])==4
        for name,delta in state['press_delta_mm'].items():
            travel=4. if name.endswith('ArrestingHook_Plunger') else 1.8
            assert math.dist(delta,[level*travel,0.,0.])<.001
        assert len(state['pedal_delta_mm'])==2
        for name,delta in state['pedal_delta_mm'].items():
            r=math.radians(76.)
            assert math.dist(delta,[-10*level*math.sin(r),0.,10*level*math.cos(r)])<.001,name
        assert len(state['aux_angles'])==10
        for name,obj in state['aux_angles'].items():
            base=90. if 'override' in name else 0.
            if 'guard' in name:
                goal_deg=base-105.*level
            elif name.endswith('_sw'):
                goal_deg=base+(-17. if level==1. else 17.)
            else:
                goal_deg=(29.-58.*level)*(1. if name.endswith('_L') else -1.)
            angle=math.radians(goal_deg)
            assert obj['total_deg']==goal_deg,name
            assert math.dist(obj['axis'],[-math.sin(angle),0.,math.cos(angle)])<.00001,name
        for name,obj in state['signed_motion'].items():
            angle=math.radians(obj['total_deg'])
            assert math.dist(obj['axis'],[-math.sin(angle),0.,math.cos(angle)])<.00001,name
    print('Matched candidate',goal,len(index['frames']),'native poses',len(index['imports']),'imports')


def baseline():
    """Register the returned asset once, retaining each full native image."""
    previous=read(OUT/'return_import.json')
    old=read(OUT/'datum_run.json')
    assert check_import('datum',R4,previous)==previous
    expected={f'datum_{tag}_{p}{seat}' for tag,row in witness.plan(False).items()
              for p in row.split() for seat in (0,1)}
    assert set(old['frames'])==expected
    assert not (HERE/INDEX).exists()
    ARCHIVE.mkdir(exist_ok=True)
    seen={}
    for k,p in sorted(old['frames'].items()):
        name=k+'.png'
        path=OUT/name
        if not path.exists():
            path=ARCHIVE/name
        with Image.open(path) as im:
            assert im.format=='PNG' and list(im.size)==p['size']
            im.verify()
        seen[k]=digest(path)
        registered(ARCHIVE/name,seen[k])
        assert digest(ARCHIVE/name)==seen[k]
    locked={'candidate_sha256':R4,'frames':seen,'run_sha256':digest(OUT/'datum_run.json'),
            'import_sha256':digest(OUT/'datum_import.json')}
    stamp=ARCHIVE/'datum.json'
    if stamp.exists():
        assert locked==read(stamp)
    else:
        write(stamp,locked)
    print(len(seen),'full size R4 inspections',digest(stamp))


def stage():
    baseline()
    original_stage()
    data=read(OUT/'installation_review.json')
    goal=data['candidate_sha256']
    assert digest(OUT/'study.glb')==goal
    previous=read(OUT/'return_import.json')
    old=read(OUT/'datum_run.json')
    current=read(OUT/'seams_run.json')
    assert check_import('datum',R4,previous)==previous
    for key in ('foot4','proof','survey','fit5','seams'):
        data['imports'][key]=check_import(key,goal,previous)
    for k in ('states','engine','index_lights','sun','materials','exposure','front_envelope_rfu_mm'):
        assert current[k]==old[k],k
    expected={f'seams_{tag}_{p}{seat}' for tag,row in witness.plan(False).items()
              for p in row.split() for seat in (0,1)}
    assert expected==set(current['frames'])
    assert len(old['frames'])==len(expected)
    for key,pose in current['frames'].items():
        prior='datum'+key[5:]
        assert pose==old['frames'][prior],key
        assert key not in data['frames']
        for name,dest in [(prior,'comparison_frames'),(key,'frames')]:
            path=(ARCHIVE if name.startswith('datum_') else OUT)/(name+'.png')
            with Image.open(path) as im:
                assert im.format=='PNG' and list(im.size)==pose['size']
                im.verify()
            data[dest][name]=digest(path)
        s=pose['state']
        data['run']['frames'][key]=dict(pose,state='seams_'+s,source_run='seams',source_state=s)
    data['run']['states'].update({'seams_'+k:v for k,v in current['states'].items()})
    data['runs']['seams']={k:v for k,v in current.items() if k!='frames'}
    data['comparison_runs']['datum']=old
    data['drums']=read(OUT/'drums.json')
    data['supports']=read(OUT/'recheck.json')
    data['precursor']=dict(sha256=R5,index='installation_review.json',index_sha256=PREVIOUS)
    integrity(data)
    write(OUT/INDEX,data)
    print('Index',digest(OUT/INDEX))


def archive():
    data=read(OUT/INDEX)
    integrity(data)
    goal=data['candidate_sha256']
    model=OUT/'study.glb'
    assert digest(model)==goal and embedded(OUT/'study_packet.html')==model.read_bytes()
    assert digest(OUT/'study_packet.html')==data['portable']['sha256']
    survey=read(OUT/'surface_summary.json')
    assert survey['candidate_sha256']==goal and survey['index_sha256']==digest(OUT/INDEX)
    assert survey['targets_sha256']==digest(OUT/'surface_targets.csv')
    record=read(HERE/'production_review.json')
    assert len(record['pass_approvals'])==2 and record['passes']==3
    assert record['decision']=='pending' and digest(HERE/'f5f_2seat.glb')==R5
    assert not (HERE/INDEX).exists()
    for key,h in (data['frames']|data['comparison_frames']).items():
        source=ARCHIVE if key.startswith('datum_') else OUT
        assert digest(source/(key+'.png'))==h,key
    ARCHIVE.mkdir(exist_ok=True)
    for key,h in data['frames'].items():
        file=ARCHIVE/(key+'.png')
        registered(file,h)
        rel=file.relative_to(HERE).as_posix()
        assert rel not in record['ue_captures']
        record['ue_captures'].append(rel)
        record['sha256'][rel]=h
    for key,h in data['comparison_frames'].items():
        # Existing R4 supplements are already archived. Do not duplicate.
        if key.startswith('datum_'):
            registered(ARCHIVE/(key+'.png'),h)
        else:
            assert digest(HERE/'evidence/installation'/(key+'.png'))==h
    registered(HERE/INDEX,digest(OUT/INDEX))
    record['sha256'][INDEX]=digest(HERE/INDEX)
    record['sha256']['f5f_2seat.glb']=goal
    record['independent_review']='Pass 3 replacement review pending for both stations.'
    record['integration_review']='Independent survey and integration decision pending.'
    record['ue_method']='UE 5.9 editor Interchange from the same GLB. The fidelity index records matched native R4 and replacement views, illumination, camera poses, mechanisms and import checks.'
    (HERE/'f5f_2seat.glb').write_bytes(model.read_bytes())
    write(HERE/'production_review.json',record)
    verify()


def verify():
    index=read(HERE/INDEX)
    integrity(index)
    record=read(HERE/'production_review.json')
    assert digest(HERE/INDEX)==record['sha256'][INDEX]
    goal=index['candidate_sha256']
    assert digest(HERE/'f5f_2seat.glb')==record['sha256']['f5f_2seat.glb']==goal
    assert len(record['pass_approvals'])==2
    for i,approval in enumerate(record['pass_approvals'],1):
        previous=read(HERE/f'pass{i}.json')
        assert approval['owner']=='Max' and approval['decision']=='approved' and approval['pass']==i
        for k in ('candidate_sha256','ue_captures'):
            assert approval[k]==previous[k]
    assert len(record['ue_captures'])==len(set(record['ue_captures']))
    for key,h in record['sha256'].items():
        assert digest(HERE/key)==h,key
    for k,h in (index['frames']|index['comparison_frames']).items():
        path=ARCHIVE if k in index['frames'] or k.startswith('datum_') else HERE/'evidence/installation'
        file=path/(k+'.png')
        assert digest(file)==h,k
        if k in index['frames']:
            assert file.relative_to(HERE).as_posix() in record['ue_captures']
    print('All registered file digests verified',len(record['sha256']),'two earlier approvals')


if __name__=='__main__':
    {'baseline':baseline,'stage':stage,'archive':archive,'verify':verify}[sys.argv[1]]()
