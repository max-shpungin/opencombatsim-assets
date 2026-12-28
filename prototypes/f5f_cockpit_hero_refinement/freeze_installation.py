# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check matched UE studies of the returned and replacement Pass 3 installations."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from PIL import Image

from coverage_views import R4
from verify_detail import embedded

HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders/pass2'
ARCHIVE=HERE/'evidence/installation'
BASE=HERE/'detail_review.json'
INDEX='installation_review.json'
R4_INDEX='bb8ea7a4ab7b7c18af24cfd3a17cd9ea78da39f2a7c0249bfbcb4cab89fe3d16'
BUILDER=HERE.parents[1]/'tools/asset_review/build_review_packet.py'


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_bytes())


def write(file,value):
    file.write_bytes((json.dumps(value,indent=2,ensure_ascii=False)+'\n').encode())


def registered(file,value):
    if file.exists():
        assert digest(file)==value,('Different bytes already archived',file)
    else:
        raw=(OUT/file.name).read_bytes()
        assert sha256(raw).hexdigest()==value
        file.write_bytes(raw)


def check_import(name,goal,old):
    info=read(OUT/f'{name}_import.json')
    assert info['sha256']==goal and not info['errors']
    assert not info['interchange_sides']['mismatches']
    assert info['max_translation_error_uu']<.001 and info['uu_per_m']==100
    assert len(info['bindings'])==456 and len(info['instrument_seats'])==178
    assert info['normal_maps'] and all(m['flip_green'] and not m['srgb']
                                      for m in info['normal_maps'].values())
    for key in ('engine','method','design_eye_uu','instrument_seats','instrument_sha256',
                'bindings','interaction_fields','portable_controls','followers','normal_maps',
                'actors','source_nodes','combiner_materials','textures','frame'):
        assert info[key]==old[key], (name,key)
    return info


def stage():
    assert digest(BASE)==R4_INDEX
    old=read(BASE)
    model=OUT/'study.glb'
    goal=digest(model)
    data=read(OUT/'study_index.json')
    assert data['candidate_sha256']==data['geometry']['sha256']==goal!=R4
    assert old['candidate_sha256']==R4
    origin=read(OUT/'return_import.json')
    assert origin['sha256']==R4
    raw=check_import('study',goal,origin)
    travel=read(OUT/'travel5.json')
    assert travel['sha256']==goal and not travel['conflicts']
    assert len(travel['checks'])>=30
    data.update(approved_sha256=old['approved_sha256'],comparison_source_sha256=R4,
                comparison_index_sha256=R4_INDEX,mechanisms=travel,
                imports={'study':raw},runs={},comparison_runs={},comparison_frames={})
    data['source_sha256']={p.name:digest(p) for p in sorted(HERE.glob('*.py'))}
    frames={}
    states={}
    for name,previous,count in [('study','study',209),('foot4','foot4',6),
                                ('survey','return',148),('proof','control',38),('fit5','fit4',64)]:
        run=read(OUT/f'{name}_run.json')
        assert check_import(name,goal,origin)==raw
        if name=='study':
            prior=old['run']
        elif name=='foot4':
            prior=old['oblique']['runs'][previous]
        else:
            prior=read(OUT/f'{previous}_run.json')
            assert check_import(previous,R4,origin)==origin
            data['comparison_runs'][previous]=prior
        for k in ('states','engine','index_lights','sun','materials','exposure','front_envelope_rfu_mm'):
            assert run[k]==prior[k],(name,k)
        # The first supplemental run also repeated two standard views.
        # Discard only identical recorded poses under the same bench state.
        if name=='survey':
            for seat in '01':
                suffix='bench_cushion'+seat
                if 'survey_'+suffix in run['frames']:
                    assert run['states']['bench']==data['runs']['study']['states']['bench']
                    assert run['frames'].pop('survey_'+suffix)==frames['study_'+suffix]
        assert len(prior['frames'])==len(run['frames'])==count
        for key,pose in run['frames'].items():
            ref=previous+key[len(name):]
            assert key.startswith(name+'_') and pose==prior['frames'][ref] and key not in frames,key
            if previous in ('return','control','fit4'):
                data['comparison_frames'][ref]=digest(OUT/(ref+'.png'))
            else:
                sig=(old if name=='study' else old['oblique'])['frames'][ref]
                assert digest(HERE/'evidence/detail'/(ref+'.png'))==sig
            file=OUT/(key+'.png')
            with Image.open(file) as im:
                assert im.format=='PNG' and list(im.size)==pose['size']
                im.verify()
            sig=digest(file)
            if name=='study':
                assert data['frames'][key]==sig
            data['frames'][key]=sig
            frames[key]=pose
        data['runs'][name]={k:v for k,v in run.items() if k!='frames'}
        states.update({name+'_'+k:v for k,v in run['states'].items()})
    assert len(frames)==465 and len(data['comparison_frames'])==250
    fitted=data['runs']['fit5']
    assert fitted['isolated_lamps']==data['comparison_runs']['fit4']['isolated_lamps']
    assert len(set(fitted['isolated_lamps']))==110
    assert fitted['states']['allLamps']['lamps']==fitted['isolated_lamps']
    # Passive stowage lid embossings must not light like switch legends.
    # Check the offending rib against the same metal next to it, then
    # turn the panel illumination off at constant camera and exposure.
    import numpy as np
    samples={}
    for seat in '01':
        rows={}
        for tag in ('night','darkPlate'):
            key=f'fit5_{tag}_throttle{seat}'
            assert frames[key]['eye_rfu_mm']==frames['study_night_throttle'+seat]['eye_rfu_mm']
            with Image.open(OUT/(key+'.png')) as shot:
                im=np.asarray(shot.convert('RGB')).astype(int)
            rows[tag]=[im[886,x].tolist() for x in (1306,1230)]
            assert max(abs(im[886,1306]-im[886,1230]))<15,rows
        assert np.max(abs(np.subtract(rows['night'],rows['darkPlate'])))<10,rows
        samples[seat]=rows
    data['stowage_rib_and_lid_rgb']=samples
    # Each entry in the union points back to its recorded run and
    # original state. Identically named states may have different setups.
    for key,pose in frames.items():
        source=key.split('_',1)[0]
        state=source+'_'+pose['state']
        assert state in states
        frames[key]=dict(pose,source_run=source,source_state=pose['state'],state=state)
    data['run']=dict(data['runs']['study'],frames=frames,states=states)
    assert data['runs']['proof']['states']['clay']['clay_slots']>0
    sdk=read(OUT/'study_sdk.json')
    assert sdk['copyright_ok'] and sdk['file_bytes']==model.stat().st_size
    data['sdk']={k:sdk['gltf'][k] for k in old['sdk'] if k!='warnings'}
    data['sdk']['warnings']=sdk['warnings']
    assert data['sdk']['total_triangles']==travel['triangles']<=250000
    packet=OUT/'study_packet.html'
    assert embedded(packet)==model.read_bytes() and packet.stat().st_size<=20*1024**2
    assert digest(BUILDER)==old['portable']['builder_sha256']
    assert digest(OUT/'staged_manifest.toml')==old['portable']['manifest_sha256']
    data['portable']=dict(bytes=packet.stat().st_size,sha256=digest(packet),
                          builder_sha256=digest(BUILDER),parity_frame='study_day_monitor0',
                          parity_sha256=digest(OUT/'study_parity.jpg'),
                          source_png_sha256=data['frames']['study_day_monitor0'],
                          parity_encoding='Full frame, GDI+ JPEG quality 95',
                          manifest_sha256=digest(OUT/'staged_manifest.toml'))
    write(OUT/INDEX,data)
    print('Matched native frames',len(frames),goal,data['sdk'],data['portable']['bytes'])

def archive():
    # Never replace a review or overwrite a historical frame in place.
    index=read(OUT/INDEX)
    goal=index['candidate_sha256']
    assert digest(OUT/'study.glb')==goal
    assert all(digest(HERE/k)==v for k,v in index['source_sha256'].items())
    record=read(HERE/'production_review.json')
    assert len(record['pass_approvals'])==2 and record['passes']==3
    assert record['decision']=='pending' and digest(HERE/'f5f_2seat.glb')==R4
    assert not (HERE/INDEX).exists()
    ARCHIVE.mkdir(exist_ok=True)
    for key,sig in index['frames'].items():
        path=ARCHIVE/(key+'.png')
        registered(path,sig)
        rel=path.relative_to(HERE).as_posix()
        assert rel not in record['ue_captures']
        record['ue_captures'].append(rel)
        record['sha256'][rel]=sig
    for key,sig in index['comparison_frames'].items():
        registered(ARCHIVE/(key+'.png'),sig)
    registered(HERE/INDEX,digest(OUT/INDEX))
    record['sha256'][INDEX]=digest(HERE/INDEX)
    record['sha256']['f5f_2seat.glb']=goal
    record['independent_review']='Pass 3 R5 is pending independent review of both stations. See installation_gate.json.'
    record['integration_review']='Pass 3 R5 is pending the independent survey and integration decision.'
    record['limitations']='Pass 3 is unapproved. UE editor studies include a simulated 64 mm eye separation. No packaged, live-input or tracked headset acceptance. Prior reach, hood and occupied clearances remain open.'
    record['ue_method']='UE 5.9 Interchange from the same GLB. See installation_review.json for matched R4 and R5 views, individual run settings, control states and evidence hashes. The neutral material and grazing light are diagnostics.'
    (HERE/'f5f_2seat.glb').write_bytes((OUT/'study.glb').read_bytes())
    write(HERE/'production_review.json',record)
    print('Archived',len(index['frames']),'pending views for',goal)


def verify():
    index=read(HERE/INDEX)
    record=read(HERE/'production_review.json')
    assert digest(BASE)==index['comparison_index_sha256']==R4_INDEX
    assert digest(HERE/INDEX)==record['sha256'][INDEX]
    goal=index['candidate_sha256']
    assert digest(HERE/'f5f_2seat.glb')==record['sha256']['f5f_2seat.glb']==goal
    assert index['imports']['study']['sha256']==index['mechanisms']['sha256']==goal
    assert index['geometry']['sha256']==goal and not index['mechanisms']['conflicts']
    for k,v in index['source_sha256'].items():
        assert digest(HERE/k)==v,k
    assert len(record['pass_approvals'])==2
    for i,approval in enumerate(record['pass_approvals'],1):
        previous=read(HERE/f'pass{i}.json')
        assert approval['owner']=='Max' and approval['decision']=='approved' and approval['pass']==i
        for k in ('candidate_sha256','ue_captures'):
            assert approval[k]==previous[k]
    assert len(record['ue_captures'])==len(set(record['ue_captures']))
    for key in record['ue_captures']:
        assert digest(HERE/key)==record['sha256'][key],key
    assert index['frames'].keys()==index['run']['frames'].keys()
    for k,h in (index['frames']|index['comparison_frames']).items():
        file=ARCHIVE/(k+'.png')
        assert digest(file)==h,k
        if k in index['frames']:
            assert file.relative_to(HERE).as_posix() in record['ue_captures']
    print('Frozen installation',goal,len(index['frames']),'UE captures, two earlier approvals')


if __name__=='__main__':
    {'stage':stage,'archive':archive,'verify':verify}[sys.argv[1]]()
