# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Collect Max's reproducibility evidence separately from the director packet."""
import sys
from custody import GLBS,REPORTS
from reader import HERE
from records import *
from plates import compare


def interlock(build,publish=False):
    report=OUT/'interlock-source'/'interlock.json'
    target=OWNER/'Technical'/'interlock.json'
    info=load(report)
    assert info['build']==build['build'] and info['delivery']==build['delivery']
    assert len(info['selector'])==14
    for name in ('interlock-source','interlock-repeat'):
        assert digest(OUT/name/'interlock.json')==digest(report)
        assert digest(OUT/name/'F5E.glb')==build['build']
        for file,sha in info['delivery'].items():assert digest(OUT/name/file)==sha
    rows=info['cases']
    assert len(rows)==8 and sum(r['samples'] for r in rows)==7748
    assert {(r['command'],r['lever_down'],r['safety_pin']) for r in rows}=={
        (t,down,pin) for t in (39.45,108.35) for down in (True,False) for pin in (True,False)}
    for r in rows:
        assert r['admitted']==(r['lever_down'] and not r['safety_pin'])
        if r['admitted']:
            assert abs(r['maximum_bolt_mm']-102)<.0001 and r['maximum_angle_deg']>34
            assert r['final_hike']==0
        else:assert r['maximum_bolt_mm']==r['maximum_angle_deg']==0
    if publish:place(report,target)
    assert digest(report)==digest(target)
    return dict(record=digest(target),samples=sum(r['samples'] for r in rows),
                admitted=sum(r['admitted'] for r in rows),refused=sum(not r['admitted'] for r in rows))


def make(current,interim):
    audit=load(OUT/'audit.json')
    frozen=FREEZE
    root=OWNER/'Technical'
    interlock(load(OUT/'rebuild.json'),publish=True)
    write(root/'README.md',(HERE/'TECHNICAL.md.in').read_text(encoding='utf-8-sig'))
    job=Job(current,'v8',audit)
    prior=folder(interim)
    old=load(prior/'run.json')
    test=load(prior/'rear_shielding.json')
    assert test['sha256']==old['sha256']!=audit['sha256']
    assert not test['contacts'] and all(v['blocked']<v['rays'] for v in test['rear_shielding'].values())
    place(prior/'rear_shielding.json',root/'lamp-interim.json')
    rows=[]
    for k,label in [('shell_R_2_rise','In transit'),('shell_L_1_beam','Port, extended'),
                    ('shell_R_2_beam','Starboard, extended')]:
        v,w=old['frames'][k],job.frames[k]
        assert matches(v,w) and v['t']==w['t']
        place(prior/(k+'.png'),root/'Interim'/(k+'.png'))
        rows.append((label,[(prior/(k+'.png'),'V8   /   Development',time(v['t'])),
                 (job.png(k),'V8   /   Candidate',time(w['t']))],caption(w),None))
    compare(root/'Lamp-rear.png','Rear of landing light',rows,'DEVELOPMENT','AIRCRAFT     /     49')
    for file in GLBS:
        assert digest(OUT/file)==digest(frozen/file)
    for key in REPORTS:
        file=key+'.json'
        assert digest(OUT/file)==digest(frozen/file)
        place(frozen/file,root/file)
    # Preserve the lamp housing, command and spectral changes as three
    # distinct transitions between frozen builds.
    prev=OUT/'review-3e27a0c2e7'
    delta=load(OUT/'acceptance-3e27a0c2e7'/'F5E-v8-verification'/'Technical'/'delta.json')
    assert set(delta)==set(GLBS)
    for k,v in delta.items():
        assert not v['removed'] and v['end']==digest(prev/k)
        assert v['added']==['material/Lens_Belly','material/Lens_Tail']
        changes=['geometry/Light_White_L','geometry/Light_White_R']
        if k==MOVE:changes+=['motion/Light_Landing_L/rotation','motion/Light_Landing_R/rotation']
        assert v['changed']==changes,(k,v)
        assert v['start']==digest(OUT/'review-06b45c03e4'/k)
    place(OUT/'acceptance-3e27a0c2e7'/'F5E-v8-verification'/'Technical'/'delta.json',root/'delta.json')
    latest=load(OUT/'delta.json')
    assert set(latest)==set(GLBS)
    for k,v in latest.items():
        assert not v['added'] and not v['removed'] and v['end']==digest(frozen/k)
        assert v['start']==digest(prev/k)
        assert v['changed']==['geometry/Light_Form_L','geometry/Light_Form_R']
    place(OUT/'delta.json',root/'formation-delta.json')
    place(OUT/'acceptance-06b45c03e4'/'F5E-v8-verification'/'Technical'/'delta.json',root/'lamp-geometry.json')
    for n in ['Nose-stations.png','Gear-curves.png','Hook-section.png']:place(OUT/n,root/n)
    for n in ['binding','check','readback','render_mesh','uv_precision']:
        place(job.path/(n+'.json'),root/(n+'.json'))
    flat=load(root/'uv_precision.json')
    assert not flat['unmatched'] and flat['source']==audit['sha256']
    assert flat['totals']==load(OWNER/'Controls'/'UV0.json')['totals']
    assert flat['uv_triangles']==load(OWNER/'Controls'/'UV0.json')['uv_triangles']
    print('SOURCE',audit['sha256'],'MATCHED STATIC',flat['totals'])


if __name__=='__main__':
    make(*sys.argv[1:])
