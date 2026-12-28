# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Register a pending fourth-pass revision without granting a decision."""
from pathlib import Path
import json,sys,hashlib,subprocess,os
root=Path(__file__).resolve().parents[1]
os.chdir(root)
d=Path('evidence/p4controls')
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
read=lambda f:json.loads(Path(f).read_bytes())
source=Path('production_review.json')
prior=d/'review_on_return.json'
delta=read(d/'change.json')
h=sha('f5f_2seat.glb')
assert h==delta['candidate_sha256']==read('control_review.json')['candidate_sha256']
active=read(source)
assert active['decision']=='hold' and active['passes']==4 and active['pending_pass4_revision']['decision']=='pending'
assert active['pass_approvals'][-1]==read('pass4_approval.json')
assert active['pass_approvals'][-1]['candidate_sha256']==delta['source_sha256']
if not prior.exists():
    assert active['pending_pass4_revision']['candidate_sha256']==delta['input_sha256']
    prior.write_bytes(source.read_bytes())
p=read(prior)
assert p['pass_approvals']==active['pass_approvals']
old=p['pending_pass4_revision']
assert old['candidate_sha256']==delta['input_sha256'] and old['decision']=='pending'
assert active['pending_pass4_revision']['candidate_sha256'] in [old['candidate_sha256'],h]
p['returned_pass4_motion']=dict(old,decision='returned',reason='Owner identified incorrect control motion in the satin review packet.')
for a in p['pass_approvals']:
    assert all(sha(f)==k for f,k in a['ue_captures'].items())
s={}
def register(path,expected=None):
    path=Path(path).as_posix()
    digest=sha(path)
    if expected is not None:assert digest==expected,path
    s[path]=digest
idx=read('control_review.json')
for k,v in idx['frames'].items():
    register('evidence/control/'+k+'.png',v)
    register(idx['native_paths'][k],v)
for k,v in read(d/'ue/freeze.json')['files'].items():
    if k.endswith('.png'):register(d/'ue'/k,v)
for a in p['pass_approvals']:s.update(a['ue_captures'])
register('evidence/ue5.png',read(d/'packet.json')['parity_sha256'])
coupling=read(d/'coupling/index.json')
assert coupling['model']==h
for name,digest in coupling['images'].items():register(d/'coupling'/(name+'.png'),digest)
screens={}
for i in (0,1):
    for key in ['home_index','first_index','home_chute','first_chute','third_vent','second_switch','second_press','survey_monitor']:
        name=(d/'ue'/f'ctrl_{key}{i}.png').as_posix()
        screens[name]=s[name]
    for key in ['study_day_monitor','heeltest_bench_both']:
        name=idx['native_paths'][key+str(i)]
        screens[name]=s[name]
p['pending_pass4_revision']=dict(candidate_sha256=h,decision='pending',supersedes_if_approved=delta['source_sha256'],
                                 ue_captures=screens,delivery=read(d/'delivery.json'))
p['ue_captures']=sorted(s)
p['sha256']=s
register('f5f_2seat.glb',h)
register('review_packet.html',read(d/'parity.json')['packet'])
for path in ['asset_manifest.toml','control_review.json','pass4/vent_sleeve.py','pass4/installed_motion.py',
             'pass4/installed_editor.py','pass4/installed_parity.mjs','pass4/control_verify.py','pass4/control_widgets.mjs',
             'pass4/control_packet.py','pass4/control_report.py','pass4/vent_clearance.py',
             d/'packet.png',d/'coupling/index.json',d/'README.md','pass4/rail_probe.py',d/'F-5F-Pass-4-Control-Motion.pdf',d/'gpu-frames.csv',d/'surface_targets.csv',
             d/'ue/freeze.json',d/'replay/freeze.json',d/'ue/samples.json',d/'replay/samples.json']:
    register(path)
for path in sorted(d.glob('*.json')):register(path)
p['ue_method']='UE 5.9.0 build 61469031 offscreen editor Interchange and SceneCapture. D3D12 SM5, RTX 5090. Six installed survey imports plus scripted control observations and a separate replay.'
p['independent_review']='motion_visual and motion_hardware checked the frozen controls at both stations. The corrected outer vent housing passed retest. Whole installation review pending.'
p['integration_review']='motion_integration checked travel, parity, latch gestures, the independent replay and eight GPU runs. Whole installation review pending.'
p['limitations']='Editor and review packet only. Synthetic displays, no live flight input or linked needle test. Existing raised helmet, thigh, sight and hood limits still apply. Intercockpit_Bulkhead import has a near-zero tangent and binormal warning. Pacing and physical headset fit unverified.'
p['rim_diagnostic']='Satin heel maps unchanged. Both stations recaptured with neutral illumination, shadow off and side lighting.'
p['checks'].update(dimensions='No changes to any node, position, UV, material or binding from the satin version. Shared sleeve indices and normals corrected.',
   construction='Zero collapsed faces, coincident tub walls or opposed normals. Both outlet sleeves inspected through azimuth, tilt and shutter movement.',
   motion='456 binding IDs, 1810 sampled commands, 4985 world-transform comparisons. No mismatches outside tolerance. 30 geometry checks plus eight vent tests. Two independent UE sweeps agree.',
   presentation='432 indexed installed poses plus 116 motion views. Locked packet verified in headless Chrome with 37 targeted controls. See evidence/p4controls.',
   texture='All 31 maps unchanged from satin. Compared four heel inserts, edges and hardware in both positions. No simulated scuffs.')
p['members']['F-5F tandem cockpit']['observation']='UE installation and motion checks on 81293e778f22. See evidence/p4controls/README.md.'
p['findings']=[p['findings'][0],
    dict(status='accepted',observation='All 456 bindings verified including 96 indicators and ten aliases. Motion, returns, deployed handle, detents and interlocks tested in both seats.',evidence='evidence/p4controls/parity.json and evidence/p4controls/chrome.json'),
    dict(status='accepted',observation='All 15 reversed outer sleeve triangles and 17 normals corrected on the shared outlet part. No added triangles.',evidence='evidence/p4controls/change.json and evidence/p4controls/vent_clearance.json'),
    dict(status='accepted',observation='23 triangles remain. Pilot and instructor live median GPU differences were +0.08725 and +0.16955 ms.',evidence='evidence/p4controls/benchmark.json'),
    dict(status='deferred',required=False,observation='A tiny slit behind the left instructor upright is present in the previous and current far-forward trim inspection.',impact='The projected sample is occluded at the ordinary seated positions tested. No control effect.',owner='Track B static trim',next_action='Recheck the hidden underside on the next authorized trim revision. See evidence/p4controls/rail_probe.json.'),
    *[f for f in p['findings'] if f['status']=='deferred']]
if '--finalize-review' in sys.argv:
    subprocess.run([sys.executable,'-B','surface_gate.py','--index','control_review.json','--ledger','control_surface.json'],check=True)
    assert read(d/'frame_inventory.json')['checked_frames']==432
    register('control_surface.json')
    p['independent_review']=p['independent_review'].replace('Whole installation review pending.','control_station and control_cabin assessed 12 installation families in both stations. See control_surface.json.')
    p['integration_review']=p['integration_review'].replace('Whole installation review pending.','control_whole verified the assembled installation, coverage and shared rear mechanism on the active survey.')
target=source.with_suffix('.pending')
target.write_bytes((json.dumps(p,indent=2)+'\n').encode())
target.replace(source)
print('Pending owner decision',h,len(s),'registered files and',len(p['ue_captures']),'capture paths')
