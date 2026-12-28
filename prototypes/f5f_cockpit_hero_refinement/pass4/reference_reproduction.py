# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reproduce the flagged inputs with the stock finisher. Does not issue a receipt."""
import hashlib, json, sys, tomllib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
repo=root.parents[1]
sys.path.insert(0,str(repo.parent/'ocs-assets/tools/proto'))
import finish_task as gate
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
d=root/'evidence/p4controls'
task=next(x for x in tomllib.loads((repo/'queue.toml').read_text())['tasks'] if x['id']== 'f5f-cockpit-hero-refinement')
diag=read(d/'reference_diagnostic.json')
approval=read(root/'pass4_approval.json')
assert sha(Path(gate.__file__))==diag['tool']
assert sha(root/'f5f_2seat.glb')==approval['candidate_sha256']==diag['candidate']
alerts={}
prereq=read(root.parent/'f5f_b8_grip_rebuild/RECEIPT.json')
protected={}
for signal in diag['signals']:
    ref=repo/'reference_docs/visual_refs'/signal['reference']
    assert signal['reference_sha256']==sha(ref)
    for f in signal['files']:
        assert signal['sha256']==sha(repo/f)
        alerts[f]=signal['reference']
        if f.startswith('prototypes/f5f_b8_grip_rebuild/'):
            orig=prereq['production_review']['sha256'][f.split('/',2)[-1]]
            assert orig==signal['sha256']
            protected[f]=orig
checked=['f5f_2seat.glb','review_packet.html','evidence/ue5.png',*approval['ue_captures']]
for name,value in approval['ue_captures'].items():assert sha(root/name)==value
repro=sorted(set(alerts)|{task['dir']+'/'+name for name in checked})
print('Rechecking all flagged paths, approved capture set, GLB, UE still, packet and control replay set',flush=True)
issues=gate.audit_zero_reference_photo_leak(repo,d/'replay',task=task,touched_rel_paths=repro)
print('Official audit on diagnostic subset',len(issues),flush=True)
for issue in issues:print(issue,flush=True)
assert all(any(f in msg and ref in msg for msg in issues) for f,ref in alerts.items())
assert len(issues)==len(alerts)
obj=dict(candidate=diag['candidate'],diagnostic_sha256=sha(d/'reference_diagnostic.json'),
    tool=diag['tool'],function='finish_task.audit_zero_reference_photo_leak',
    scope='Targeted reproduction, not the full production dry run. Original packs and owner studies. All flagged paths, all approved captures, installed GLB and review HTML, UE still and replay.',
    additional_paths=checked,scan_dir='evidence/p4controls/replay',
    prerequisite_receipt_matches=protected,errors=issues)
(d/'reference_reproduction.json').write_bytes((json.dumps(obj,indent=2)+'\n').encode('utf8'))
