# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Install the exact approved file, register the native UE frames and rerun both SDK checks."""
from pathlib import Path
import hashlib, json, os, subprocess, tomllib
from PIL import Image

root=Path(__file__).resolve().parents[1]
os.chdir(root)
stage=Path('_renders/pass2')
release=Path('evidence/release')
release.mkdir(exist_ok=True)
read=lambda p:json.loads(Path(p).read_bytes())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d):
    Path(p).write_bytes((json.dumps(d,indent=2)+'\n').encode())

src=stage/'fillet.glb'
dest=Path('f5f_2seat.glb')
key=sha(src)
assert key=='078ffdf0a2c56b41ae3850d2a162f2452d7723142fdaa0b844520c77245953a0'
assert sha(dest) in {key,'40ee0ac6728855ccf7d441a10bd3d78a7fca8b5c2a13af53ef52f8db227cb2bf'}
p=read('production_review.json')
approvals=p['pass_approvals'][:2]+[read(f'pass{i}_approval.json') for i in (3,4)]
assert [a['pass'] for a in approvals]==[1,2,3,4]
for a in approvals:
    assert a['owner']=='Max' and a['decision']=='approved'
    if a['pass']>2: assert a['candidate_sha256']==key
    for f,h in a['ue_captures'].items(): assert sha(f)==h,f
index=Path('evidence/p4/staged_review.json')
data=read(index)
assert key==data['candidate_sha256']
images=Path('evidence/acceptance')
images.mkdir(exist_ok=True)
shots={}
for k,h in data['frames'].items():
    f=Path(data['native_paths'][k])
    assert sha(f)==h
    target=images/(k+'.png')
    if not target.exists(): os.link(f,target)
    assert sha(target)==h
    shots[target.as_posix()]=h
Path('acceptance_review.json').write_bytes(index.read_bytes())
for a in approvals: shots.update(a['ue_captures'])
for f in Path('evidence/p4/edge-inspection').glob('*.png'):
    assert sha(f)==read(f.parent/'index.json')['images'][f.stem]
    shots[f.as_posix()]=sha(f)
# Full-frame, downsampled parity thumbnail only. Keep its native source and both stations.
with Image.open(data['native_paths']['study_day_monitor0']) as img:
    img.convert('RGB').resize((1152,648),Image.Resampling.LANCZOS).save('evidence/ue5.png',optimize=True)
shots['evidence/ue5.png']=sha('evidence/ue5.png')
m=Path('asset_manifest.toml')
manifest=m.read_text().replace('max_triangles = 250000','max_triangles = 400000').replace('"finish.py"','"build_fillet.py"')
cfg=tomllib.loads(manifest)
assert cfg['primary_file']==dest.name and cfg['max_file_bytes']==20971520>=src.stat().st_size
assert cfg['max_triangles']==400000 and cfg['seat_count']==2 and cfg['quality_tier']=='hero_cockpit'
if sha(dest)!=key:
    dest.write_bytes(src.read_bytes())
    m.write_bytes(manifest.encode())
assert sha(dest)==key and tomllib.loads(m.read_text())==cfg
assert p['decision']!='accepted'
p.update(decision='hold',passes=4,pass_approvals=approvals,ue_captures=sorted(shots),
         sha256={dest.name:key,**shots},ue_method='UE 5.9 editor. See pass4/README.md and acceptance_review.json.',
         independent_review='Installed review in progress',integration_review='Pending installed evidence checks',
         limitations='Editor only. See pass4/README.md. Production gates pending.')
save('production_review.json',p)
runner=Path('../../../ocs-local/target/release/ocs-runner.exe').resolve()
for name,path in [('installed',m),('baseline',Path('_renders/preserve/GPU-Baseline-250k/forge_manifest.toml'))]:
    r=subprocess.run([runner,'check-asset','--manifest',path,'--json'],capture_output=True,check=True)
    record=json.loads(r.stdout)
    print(name,sha(runner),record.keys(),str(record)[:200])
    save(release/(name+'.json'),record)
print('Registered',len(shots),'images',sha(dest),Path('evidence/ue5.png').stat().st_size)
