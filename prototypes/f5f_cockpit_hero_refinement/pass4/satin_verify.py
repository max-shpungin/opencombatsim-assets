# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check the complete revised Pass 4 evidence against its installed model."""
from pathlib import Path
import json,hashlib,sys,csv,struct
from PIL import Image
root=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(root))
d=root/'evidence/p4satin'
read=lambda file:json.loads(file.read_bytes())
sha=lambda file:hashlib.sha256(file.read_bytes()).hexdigest()
b=read(d/'benchmark.json')
a,h=b['models'].values()
stage=root/'_renders/pass2'
assert a==sha(root/'_renders/preserve/GPU-Baseline-250k/forge.glb')
assert h==sha(stage/'clean.glb')==sha(root/'f5f_2seat.glb')==read(d/'change.json')['candidate_sha256']
assert sha(stage/'fillet.glb')==read(root/'pass3_approval.json')['candidate_sha256']==read(d/'change.json')['source_sha256']
assert read(root/'pass4_approval.json')['candidate_sha256']==sha(stage/'fillet.glb')
assert read(d/'installed.json')['gltf']['total_triangles']==399977
assert sha(root/'satin_review.json')==sha(d/'staged_review.json')
assert sha(stage/'surface_targets.csv')==sha(d/'surface_targets.csv')
assert read(root/'pass3_approval.json')['decision']=='approved'
assert all(sha(root/f)==s for f,s in read(stage/'fillet_sources.json')['scripts'].items())
raw=(stage/'clean.glb').read_bytes()
import enamel
before=(stage/'heelwidth.glb').read_bytes()
change=read(d/'change.json')
assert sha(stage/'heelwidth.glb')==change['input_sha256']
assert read(d/'rim_audit.json')['candidate']==h
assert sha(root/'pass4/enamel.py')==read(d/'generation.json')['script']
assert change['modified_images']==[29,28,30]
base,initial=enamel.unpack(before)
final,new=enamel.unpack(raw)
images={base['images'][i]['bufferView'] for i in change['modified_images']}
changed={i for i in range(len(base['bufferViews'])) if enamel.payload(base,initial,i)!=enamel.payload(final,new,i)}
assert changed==images
for field in ('buffers','bufferViews'):base.pop(field);final.pop(field)
assert base==final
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
