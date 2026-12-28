# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Install the review candidate with prior approvals intact and validation on hold."""
from pathlib import Path
import hashlib, json, os, subprocess, tomllib
from PIL import Image

root=Path(__file__).resolve().parents[1]
os.chdir(root)
stage=Path('_renders/pass2')
release=Path('evidence/p4fix')
release.mkdir(exist_ok=True)
read=lambda p:json.loads(Path(p).read_bytes())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d):
    Path(p).write_bytes((json.dumps(d,indent=2)+'\n').encode())

src=stage/'heelwidth.glb'
dest=Path('f5f_2seat.glb')
key=sha(src)
delta=read(release/'change.json')
assert key==delta['candidate_sha256']=='348f774cd3f30710b8a70bf96d3d3d3a15d194646fdb4bd61976a2e3a4a7b81b'
prior=delta['source_sha256']
assert sha(stage/'fillet.glb')==prior
# Keep the original difference alarm and verify the full-frame evidence for the retest.
audit=read(release/'rim_audit.json')
assert audit['sources'][-1]==key and audit['original_check']['exit']==1
checks=[r for k,r in audit['regions'].items() if '_retest_' in k]
assert len(checks)==15 and sum(r['flag_count'] for r in checks)==66
for r in checks:
    assert len(r['all_flagged_pixels'])==r['flag_count']
    for px in r['all_flagged_pixels']:
        left,c,right=px['after']
        assert c-px['before'][1]>=9 and abs(c-(left+right)/2)<=2.5
for k,v in audit['frames'].items():
    if 'seam' in v:assert v['seam'][-1]['p95_local_dip']<4
    if k.endswith('0'):assert v['changed_pixels']==0
assert sha(dest) in {key,prior}
p=read('production_review.json')
approvals=p['pass_approvals'][:2]+[read(f'pass{i}_approval.json') for i in (3,4)]
assert [a['pass'] for a in approvals]==[1,2,3,4]
for a in approvals:
    assert a['owner']=='Max' and a['decision']=='approved'
    if a['pass']>2: assert a['candidate_sha256']==prior
    for f,h in a['ue_captures'].items(): assert sha(f)==h,f
index=Path('evidence/p4fix/staged_review.json')
data=read(index)
assert key==data['candidate_sha256']
images=Path('evidence/heelplates')
images.mkdir(exist_ok=True)
shots={}
for k,h in data['frames'].items():
    f=Path(data['native_paths'][k])
    assert sha(f)==h
    target=images/(k+'.png')
    if not target.exists(): os.link(f,target)
    assert sha(target)==h
    shots[target.as_posix()]=h
Path('heelplates_review.json').write_bytes(index.read_bytes())
for a in approvals: shots.update(a['ue_captures'])
for f in data['native_paths'].values():
    shots[f]=sha(f)
# Full-frame, downsampled parity thumbnail only. Keep its native source and both stations.
with Image.open(data['native_paths']['study_day_monitor0']) as img:
    img.convert('RGB').resize((1152,648),Image.Resampling.LANCZOS).save('evidence/ue5.png',optimize=True)
shots['evidence/ue5.png']=sha('evidence/ue5.png')
m=Path('asset_manifest.toml')
manifest=m.read_text().replace('max_triangles = 250000','max_triangles = 400000').replace('"build_fillet.py"','"pass4/heelguard.py"')
cfg=tomllib.loads(manifest)
assert cfg['primary_file']==dest.name and cfg['max_file_bytes']==20971520>=src.stat().st_size
assert cfg['max_triangles']==400000 and cfg['seat_count']==2 and cfg['quality_tier']=='hero_cockpit'
if sha(dest)!=key:
    dest.write_bytes(src.read_bytes())
    m.write_bytes(manifest.encode())
assert sha(dest)==key and tomllib.loads(m.read_text())==cfg
assert p['decision']!='accepted'
if sha(dest)==key and p['sha256'][dest.name]==prior:
    save(Path('evidence/release/prior_review.json'),p)
p.update(rim_diagnostic='Original difference alarm retained. See evidence/p4fix/rim_audit.json and the independent heel review.',pending_pass4_revision=dict(candidate_sha256=key,decision='pending',supersedes_if_approved=prior),decision='hold',passes=4,pass_approvals=approvals,ue_captures=sorted(shots),
         sha256={dest.name:key,**shots},ue_method='UE 5.9 editor. See pass4/README.md and heelplates_review.json.',
         independent_review='Updated UV review in progress',integration_review='Pending installed evidence checks',
         limitations='Editor only. See pass4/README.md. Revised Pass 4 decision and production gates pending.')
save('production_review.json',p)
runner=Path('../../../ocs-local/target/release/ocs-runner.exe').resolve()
for name,path in [('installed',m)]:
    r=subprocess.run([runner,'check-asset','--manifest',path,'--json'],capture_output=True,check=True)
    record=json.loads(r.stdout)
    print(name,sha(runner),record.keys(),str(record)[:200])
    assert record['gltf']['total_triangles']==399977 and record['file_bytes']==20677076
    save(release/(name+'.json'),record)
print('Registered',len(shots),'images',sha(dest),Path('evidence/ue5.png').stat().st_size)
