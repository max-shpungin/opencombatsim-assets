# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check the complete revised Pass 4 evidence against its installed model."""
from pathlib import Path
import json,hashlib,sys,csv,struct
from PIL import Image
root=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(root))
d=root/'evidence/p4controls'
read=lambda file:json.loads(file.read_bytes())
sha=lambda file:hashlib.sha256(file.read_bytes()).hexdigest()
b=read(d/'benchmark.json')
a,h=b['models'].values()
stage=root/'_renders/pass2'
assert a==sha(root/'_renders/preserve/GPU-Baseline-250k/forge.glb')
import os
from control_packet import check
check()
delta=read(d/'change.json')
assert h==sha(root/'f5f_2seat.glb')==delta['candidate_sha256']
assert delta['input_sha256']==sha(stage/'clean.glb')
assert sha(stage/'fillet.glb')==read(root/'pass3_approval.json')['candidate_sha256']==delta['source_sha256']
prior=read(d/'original_pass4_approval.json')
assert prior['candidate_sha256']==sha(stage/'fillet.glb') and prior['decision']=='approved'
owner=read(root/'pass4_approval.json')
assert owner['candidate_sha256']==h and owner['decision']=='approved' and owner['owner']=='Max'
assert owner['supersedes']==prior['candidate_sha256']
assert owner==read(root/'production_review.json')['pass_approvals'][3]
assert owner['delivery']==read(d/'delivery.json')
assert len(owner['ue_captures'])==20 and all(sha(root/k)==value for k,value in owner['ue_captures'].items())
assert read(d/'installed.json')['gltf']['total_triangles']==399977
assert read(d/'travel5.json')['conflicts']=={} and len(read(d/'vent_clearance.json')['checks'])==8
assert read(d/'vent_clearance.json')['candidate']==h
raw=(root/'f5f_2seat.glb').read_bytes()
import enamel
first,initial=enamel.unpack((stage/'clean.glb').read_bytes())
second,updated=enamel.unpack(raw)
assert first==second
diff=[i for i in range(len(first['bufferViews'])) if enamel.payload(first,initial,i)!=enamel.payload(second,updated,i)]
assert diff==sorted(delta['modified_buffer_views']) and len(diff)==2
assert len(delta['reoriented_faces'])==15 and len(delta['reversed_normals'])==17
base,again=d/'ue',d/'replay'
for path in (base,again):
    freeze=read(path/'freeze.json')
    assert freeze['candidate']==h
    for file,digest in freeze['files'].items():assert sha(path/file)==digest,file
    for file,digest in freeze['source'].items():
        p=d/'initial_editor.py' if path==base and file=='installed_editor.py' else root/'pass4'/file
        assert sha(p)==digest
    assert read(path/'ctrl_run.json')['run']==read(path/'samples.json')['run']
    assert read(path/'editor.json')['bindings']==read(d/'gpu/00A/import.json')['bindings']
samples,repeat=[read(path/'samples.json') for path in (base,again)]
assert samples.pop('run')!=repeat.pop('run') and samples==repeat
assert samples['rest']==samples['return'] and len(samples['rest'])==469
assert len(samples['samples'])==1810 and len({x[0] for x in samples['samples']})==456
assert all(read(base/f)==read(again/f) for f in ('third.json','survey.json'))
parity=read(d/'parity.json')
chrome=read(d/'chrome.json')
assert chrome['packet']==parity['packet']==sha(root/'review_packet.html')
assert parity['candidate']==h and parity['measurements']==4985 and not parity['failed']
assert chrome['rows']==456 and len(chrome['operations'])==37 and chrome['screenshot']==sha(d/'packet.png')
assert not read(d/'review_assets_scan.json')['findings']
for f,expected in read(d/'review_assets_scan.json')['hashes'].items():assert sha(root.parents[1]/f)==expected,f
for k,v in read(d/'delivery.json').items():
    p={'.html':root/'review_packet.html','.glb':root/'f5f_2seat.glb','.pdf':d/k}[Path(k).suffix]
    assert sha(p)==v['sha256'] and p.stat().st_size==v['bytes']
print('Installed GLB, initial and replayed travel, packet and local delivery inputs agree.')
for k in ('pilot_live','instructor_live'):
    stats=b['summary'][k]['stats']
    assert stats['A']['GPUTime']['n']==stats['B']['GPUTime']['n']==768
    diff=stats['B']['GPUTime']['median']-stats['A']['GPUTime']['median']
    print(k,diff,'ms')
    assert diff<=.50
doc=json.loads(raw[20:20+int.from_bytes(raw[12:16],'little')])
assert len(raw)==20736268 and len(doc['materials'])==24 and len(doc['textures'])==31
assert 'CC BY-SA 4.0' in doc['asset']['copyright']
assert all(not m.get('doubleSided') or m['alphaMode']=='BLEND' for m in doc['materials'])
prim=[p for n in doc['nodes'] if 'mesh' in n for p in doc['meshes'][n['mesh']]['primitives']]
assert len(prim)==736 and sum(doc['accessors'][p['indices']]['count'] for p in prim)==399977*3
assert sha(d/'gpu-frames.csv')==b['frames_sha256']
with (d/'gpu-frames.csv').open() as f:
    rows=list(csv.DictReader(f))
assert len(rows)==8192 and sum(int(r['retained']) for r in rows)==6144
if '--motion' in sys.argv:sys.exit(0)
idx=read(d/'staged_review.json')
survey=read(d/'surface_summary.json')
assert h==idx['candidate_sha256']==survey['candidate_sha256']
assert sha(d/'staged_review.json')==survey['index_sha256']
assert sha(d/'surface_targets.csv')==survey['targets_sha256']
assert len(idx['frames'])==survey['frames']==432
def checkfile(p,filehash,frame):
    assert sha(p)==filehash,p
    with Image.open(p) as image:
        assert tuple(frame['size'])==image.size and image.format=='PNG'
        image.verify()
for k,digest in idx['frames'].items():
    checkfile(root/idx['native_paths'][k],digest,idx['run']['frames'][k])
bindings=read(d/'gpu/00A/import.json')['bindings']
assert len(bindings)==456
primary=d/'views'/h[:12]
for q in (primary,d/'supplement1',d/'supplement2',d/'edge-inspection',d/'rails',d/'contact'):
    r=read(q/'index.json')
    ue=read(q/'import.json')
    assert r['model']==ue['sha256']==h and not ue['errors']
    assert ue['bindings']==bindings
    for k,digest in r['images'].items():
        checkfile(q/(k+'.png'),digest,r['capture']['frames'][k])
        if k.startswith('p4_') and k.split('_')[1] in ('dm','dg','lc1','lc2','lost','manual','off'):
            assert k.replace('p4_','study_',1) not in idx['frames']
cap=read(primary/'index.json')['capture']
assert set(cap['isolated_lamps'])==set(doc['extras']['lens_channels']) and len(cap['isolated_lamps'])==110
for state in ('day','night'):
    for seat in range(2):
        for key,w in [('monitor',1920),('qhd',2560),('wide',3440)]:
            f=cap['frames'][f'p4_{state}_{key}{seat}']
            assert not f['hood'] and f['occupied']==bool(seat)
            assert f['size']==[w,1080 if w==1920 else 1440] and f['offset_rfu_mm']==[0,0,[18,50][seat]]
m=read(d/'supplement2/index.json')['capture']['states']
assert m['dm']['synthetic_sight']['Az']==0 and not m['lost']['synthetic_sight']['Locked']
assert m['lc1']['selector']=='A/A1' and m['lc2']['selector']=='A/A2'
assert not m['off']['active'] and m['manual']['values']['reticle_mils']==m['off']['values']['reticle_mils']==40
assert set(m['dm']['active'])>={'rear_fcs_lamp','rear_camera_lamp'}
assert set(m['dg']['active'])>={'rear_mode_lamp','rear_camera_lamp'}
fit={k:read(d/'fit'/(k+'.json')) for k in ('picking','geometry','instruments','head','leg_fit','travel5','openings')}
assert all(v['sha256']==h for v in fit.values())
assert not fit['travel5']['conflicts'] and len(fit['travel5']['checks'])==30
assert not fit['instruments']['results']['conflicts']
assert fit['geometry']['outside']['50']['offset']=={'clear':363}
assert fit['geometry']['ring_rise_mils_lateral_mm']['18/25/0']['rim']=={'clear':720}
assert len(fit['picking']['reachable'])==18 and all(not v['lost'] for v in fit['picking']['rays'])
assert all(v['normalized']>1 for v in fit['head']['rows'] if v['height']!=85)
assert len(fit['leg_fit']['possible_contact'])==18
print('Verified',h,'432 indexed views, 456 bindings, 110 lights, 8192 timing rows')
print('Separate surface, packet and owner checks apply.')
old=read(root/'satin_review.json')
assert old['run']['frames']==idx['run']['frames']
compare={k:v for k,v in idx['frames'].items() if v!=old['frames'][k]}
if '--stage' in sys.argv:
    target=root/'control_review.json'
    if not target.exists():target.write_bytes((d/'staged_review.json').read_bytes())
    assert sha(target)==survey['index_sha256']
    directory=root/'evidence/control'
    directory.mkdir(exist_ok=True)
    for name,digest in idx['frames'].items():
        path=directory/(name+'.png')
        if not path.exists():os.link(root/idx['native_paths'][name],path)
        assert sha(path)==digest
    for name in ('surface_summary.json','surface_targets.csv'):
        src=d/name
        tmp=stage/name
        if sha(tmp)!=sha(src):
            assert sha(tmp)==sha(d.parent/'p4satin'/name)
            tmp.write_bytes(src.read_bytes())
    freeze=dict(candidate=h,previous=delta['input_sha256'],poses_checked=432,
                changed_pngs=sorted(compare),identical_pngs=432-len(compare),
                driver='pass4/installed_motion.py',first_source_record='ue/freeze.json named control_motion.py instead of the imported installed_motion.py. initial_editor.py retains the exact first script.',
                corrected_source_record='replay/freeze.json',matched_sweeps=len(samples['samples']),
                matched_components=len(samples['rest']),matched_poses=['third','survey'])
    (d/'verification.json').write_bytes((json.dumps(freeze,indent=2)+'\n').encode())
assert sha(root/'control_review.json')==survey['index_sha256']
assert sha(stage/'surface_summary.json')==sha(d/'surface_summary.json')
assert sha(stage/'surface_targets.csv')==survey['targets_sha256']
print(len(compare),'non-identical PNGs from 432 matched origins and states')
