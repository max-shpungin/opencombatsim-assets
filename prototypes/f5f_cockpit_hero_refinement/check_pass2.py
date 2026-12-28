# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Prepare lamp masks, check unchanged parts and compare the two UE imports."""
from dataclasses import replace
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders'/'pass2'
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(next(HERE.parent.glob('p11_*')))]
from instrument_audit import Export,motion
from generate import Assembly,pass1

GLB=HERE/'f5f_2seat.glb'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def atlas(model,doc,blob):
    v=doc['bufferViews'][doc['images'][27]['bufferView']]
    assert doc['images'][27]['name']=='F2_Annunciators_Emission'
    start=v['byteOffset']
    light=np.asarray(Image.open(io.BytesIO(blob[start:start+v['byteLength']]))).max(-1)
    assert light.shape==(2048,2048)
    result={}
    for name,key in [('Rear_master_caution_btn_Insert','MASTER'),('Rear_F2_Fire_l_Insert','left FIRE'),
                     ('Rear_F2_Fire_r_Insert','right FIRE')]:
        part,=[p for p in model.parts if p.node==name]
        x,y=np.rint(part.uv.min(0)*2048-.5).astype(int)
        u,v=np.rint(part.uv.max(0)*2048-.5).astype(int)
        j,i=np.where(light[y:v+1,x:u+1]>=128)
        points=np.column_stack([i+x+.5,j+y+.5])/2048
        if key=='MASTER':
            top=j<(v-y)/2
            result[name]={key:points[top].tolist(),'CAUTION':points[~top].tolist()}
        else:
            result[name]={key:points.tolist()}
    (OUT/'atlas.json').write_text(json.dumps(dict(sha256=model.hash,points=result)))


def streams(doc,blob):
    for v in doc['bufferViews']:
        start=v['byteOffset']
        yield blob[start:start+v['byteLength']]


def compare(doc,blob):
    prior=Assembly()
    for k in prior.doc.keys()-{'asset','meshes','accessors','bufferViews','buffers'}:
        assert prior.doc[k]==doc[k],k
    assert prior.doc['asset']['copyright']==doc['asset']['copyright']
    old=list(streams(prior.doc,prior.blob))
    new=list(streams(doc,blob))
    assert len(old)==len(new)
    changed={i for i,(x,y) in enumerate(zip(old,new)) if x!=y}
    affected=[]
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        mesh=node['mesh']
        for p,q in zip(doc['meshes'][mesh]['primitives'],prior.doc['meshes'][mesh]['primitives'],strict=True):
            assert all(p[k]==q[k] for k in ('attributes','indices','material'))
            ids=[p['indices'],*p['attributes'].values()]
            for i in ids:
                if doc['accessors'][i]['bufferView'] not in changed:
                    assert doc['accessors'][i]==prior.doc['accessors'][i]
            if p==q and not any(doc['accessors'][i]['bufferView'] in changed for i in ids):
                continue
            name=node['name']
            assert name.removeprefix('Rear_').startswith(('Needle_Altimeter_','Needle_RPM_','Needle_VSI_',
                                                          'Needle_AOA_','Needle_EGT_')) or name in (
                                                          'sight_camera_load_lock','Dial_Standby_Aircraft','Rear_Dial_Standby_Aircraft','Pilot_Fittings','Instructor_Fittings')
            assert p['material']==0
            affected.append(name)
    assert len(affected)==23
    assert all(img['bufferView'] not in changed for img in doc['images'])
    return dict(changed_nodes=affected,changed_views=sorted(changed))


def sweeps(model,doc):
    # Recover the P-11 material group names from coalesced primitive runs.
    table={n['name']:n for n in doc['nodes']}
    parts=[]
    for p in model.parts:
        node=table[p.node]
        section,=[r for r in doc['meshes'][node['mesh']]['primitives']
                  if doc['materials'][r['material']]['name']==p.material]
        runs=section.get('extras',{}).get('source_runs',[(p.material,len(p.faces))])
        cursor=0
        for paint,num in runs:
            parts.append(replace(p,faces=p.faces[cursor:cursor+num],material=paint))
            cursor+=num
        assert cursor==len(p.faces)
    model.parts=parts
    model.owner=np.repeat(np.arange(len(parts)),[len(p.faces) for p in parts])
    return motion(model)


def measure():
    raw=GLB.read_bytes()
    size=int.from_bytes(raw[12:16],'little')
    doc=json.loads(raw[20:20+size])
    blob=raw[28+size:]
    model=Export(raw,read_art=False)
    OUT.mkdir(parents=True,exist_ok=True)
    atlas(model,doc,blob)
    diff=compare(doc,blob)
    subprocess.run(['blender','-b','--factory-startup','--python-exit-code','1','-P',str(HERE/'rays.py')],check=True)
    geom=json.loads((OUT/'geometry.json').read_bytes())
    assert geom['sha256']==digest(GLB)
    test=sweeps(model,doc)
    assert not test['conflicts'],test['conflicts']
    assert all(geom['quality'][k]==0 for k in ('collapsed','collapsed_uv_on_live','opposed_normals','uv_half_invalid'))
    assert geom['quality']['min_normal_length']>.999
    assert all(not row['blocked'][rise] for row in geom['lamp_ink'].values() for rise in ('50','70'))
    for sweep in geom['outside'].values():
        assert sweep['offset']=={'clear':363} and sweep['offset_horizon']=={'clear':81}
    assert geom['ring_rise_mils_lateral_mm']['18/25/0']['rim']=={'clear':720}
    geom['motion']=dict(rotors=len(test['rotors']),flags=len(test['linear_flags']),
                        adjacent_pairs=test['adjacent_pairs'],margin_mm=test['margin_mm'],
                        conflicts=test['conflicts'])
    (OUT/'motion.json').write_text(json.dumps(test,indent=2))
    return dict(delta=diff,geometry=geom)



KEEP=['day_camera0','day_edge0','day_sight0','night_center0','night_zoom0','night_lean0',
      'day_zoom0','day_brow1','day_high1','night_brow1','night_high1','day_eye1','night_eye1',
      'day_flight0','night_flight0','day_lower0','day_engine0','night_engine0',
      'day_flight1','night_flight1','night_lower1','night_engine1','day_low1']
KEEP += [f'{s}_{pose}{seat}' for seat in (0,1) for s in ('day','night') for pose in ('scan','trial')]
KEEP += ['before_'+s for s in ('day_camera0','day_flight0','night_flight0','day_lower0',
                                 'day_engine0','night_engine0','night_flight1','night_lower1','night_engine1',
                                 'day_low1','day_trial0','night_trial0','day_trial1','night_trial1')]


KEEP += ['day_radio1','night_radio1','day_plate1','night_plate1','day_side1',
         'turn_standby0','turn_standby1','turn_camera0','turn_flight0','turn_engine0','turn_lower1',
         'before_turn_standby0','before_day_radio1','before_night_radio1','before_turn_lower1']


def renders():
    old,new=[json.loads((OUT/(k+'import.json')).read_bytes()) for k in ('before_','')]
    assert old['sha256']==pass1.EXPECTED==digest(pass1.GLB) and new['sha256']==digest(GLB)
    for k in ('bindings','instrument_sha256','instrument_seats','interaction_fields','design_eye_uu',
              'source_nodes','engine','normal_maps','followers','actors','portable_controls'):
        assert old[k]==new[k],k
    for report in [old,new]:
        assert not report['errors'] and not report['interchange_sides']['mismatches']
        assert len(report['bindings'])==456 and len(report['instrument_seats'])==178
        assert len([n for n in report['instrument_seats'] if 'Needle_' in n])==59
    before,after=[json.loads((OUT/(k+'run.json')).read_bytes()) for k in ('before_','')]
    for k in ('states','engine','materials','front_envelope_rfu_mm','exposure','sun'):
        assert before[k]==after[k],k
    assert after['materials']['lamps']==110
    states=after['states']
    assert [states[k]['latch_mm'] for k in ('day','turn','night')]==[0.,6.3,0.]
    for prefix in ('','Rear_'):
        step=states['turn']['motion']
        assert abs(step[prefix+'Needle_AOA_0'][0]+42.721519)<.00001
        assert step[prefix+'Dial_Standby_Aircraft'][3]==1.25
        assert step[prefix+'Dial_Standby_Ball'][0]==21.
        assert step[prefix+'Dial_Attitude_Ball'][0]==21.
    frames=after['frames']|before['frames']
    assert len(frames)==110 and len(KEEP)==len(set(KEEP))
    for name,row in after['frames'].items():
        assert row==before['frames']['before_'+name],name
        assert row['occupied']==bool(row['seat']) and not row['hood']
    for label in ('day','night'):
        for seat in (0,1):
            current,trial=[frames[f'{label}_{key}{seat}'] for key in ('scan','trial')]
            for field in current.keys()-{'offset_rfu_mm','eye_rfu_mm'}:
                assert current[field]==trial[field],field
            if seat:
                lower=frames[label+'_radio1']
                assert lower['offset_rfu_mm']==[0,0,50]
                assert all(lower[k]==current[k] for k in current.keys()-{'offset_rfu_mm','eye_rfu_mm'})
            assert current['offset_rfu_mm']==[0,0,85*seat] and trial['offset_rfu_mm']==[0,0,70 if seat else 18]
    for name in frames:
        with Image.open(OUT/(name+'.png')) as im:
            assert list(im.size)==frames[name]['size']
            im.verify()
    summary={k:after[k] for k in ('engine','materials','front_envelope_rfu_mm','states','sun','exposure')}
    summary['frame_pairs_tested']=len(after['frames'])
    summary['imports']={k:new[k] for k in ('method','design_eye_uu','max_translation_error_uu',
                                          'source_nodes','errors','instrument_sha256')}
    summary['frames']={name:frames[name] for name in KEEP}
    summary['before_sha256']=old['sha256']
    summary['candidate_sha256']=new['sha256']
    summary['ue_captures']={f'evidence/p2/{key}.png':digest(OUT/(key+'.png')) for key in KEEP}
    return summary


def verify():
    index=HERE/'pass2.json'
    data=json.loads(index.read_bytes())
    assert digest(GLB)==data['candidate_sha256']
    assert digest(pass1.GLB)==data['before_sha256']==pass1.EXPECTED
    assert digest(index) in (HERE/'CHECKPOINT.md').read_text('utf8')
    record=json.loads((HERE/'production_review.json').read_bytes())
    approved,=record['pass_approvals'][:1]
    prior=json.loads((HERE/'pass1.json').read_bytes())
    assert approved['pass']==1 and approved['candidate_sha256']==prior['candidate_sha256']
    assert approved['ue_captures']==prior['ue_captures']
    for path,value in (approved['ue_captures']|data['ue_captures']).items():
        assert digest(HERE/path)==value==record['sha256'][path] and path in record['ue_captures'],path
    print('Pass 1 record, pass 2 GLB and',len(data['ue_captures']),'pass 2 frames verified.')


def main():
    import argparse
    import shutil
    parser=argparse.ArgumentParser()
    cmd=parser.add_mutually_exclusive_group()
    cmd.add_argument('--verify',action='store_true')
    cmd.add_argument('--freeze',action='store_true')
    args=parser.parse_args()
    if args.verify:
        verify()
        return
    result=renders()|measure()
    if args.freeze:
        directory=HERE/'evidence'/'p2'
        directory.mkdir(parents=True,exist_ok=False)
        for name,value in result['ue_captures'].items():
            shutil.copyfile(OUT/Path(name).name,HERE/name)
            assert digest(HERE/name)==value
        with (HERE/'pass2.json').open('x',encoding='utf8',newline='\n') as f:
            json.dump(result,f,indent=2)
            f.write('\n')
        print('Pass 2 index',digest(HERE/'pass2.json'))
    print(len(result['ue_captures']),'views',result['candidate_sha256'])


if __name__=='__main__':
    main()
