# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Prepare the decision record after inspection. Owner approval is deliberately separate."""
import hashlib,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
d=root/'evidence/p4fix'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
key=sha(root/'f5f_2seat.glb')
p=read(root/'production_review.json')
assert p['decision']=='hold' and key==read(d/'change.json')['candidate_sha256']
assert p['pass_approvals'][-1]==read(root/'pass4_approval.json')
assert p['pass_approvals'][-1]['candidate_sha256']==read(d/'change.json')['source_sha256']
assert sha(root/'review_packet.html')==read(d/'packet.json')['sha256']
assert read(d/'delivery.json')['F-5F-Pass-4-Heel-Plates.glb']['sha256']==key
assert read(root/'heelplates_surface.json')['candidate_sha256']==key
assert read(d/'frame_inventory.json')['checked_frames']==432
assert read(d/'benchmark.json')['models']['B']==key
assert read(d/'installed.json')['file_bytes']==20677076
assert read(d/'fit/travel5.json')['conflicts']=={}
screens={}
for k in ('contact/heeltest_bench_heel1','contact/heeltest_bench_foot1','contact/heeltest_bench_both0','contact/heeltest_bench_both1','gpu/01B/dual_day_eye0','gpu/01B/dual_day_eye1','views/'+key[:12]+'/p4_day_monitor0','views/'+key[:12]+'/p4_day_monitor1'):
    path=d/(k+'.png')
    rel=path.relative_to(root).as_posix()
    screens[rel]=sha(path)
    if rel not in p['ue_captures']:p['ue_captures'].append(rel)
    p['sha256'][rel]=sha(path)
p['pending_pass4_revision']['ue_captures']=screens
p['pending_pass4_revision']['delivery']=read(d/'delivery.json')
for path in [root/'asset_manifest.toml',root/'review_packet.html',root/'heelplates_surface.json',
             root/'heelplates_review.json',d/'browser.png',d/'F-5F-Pass-4-Heel-Plates.pdf',d/'benchmark.json',
             d/'rim_audit.json',d/'surface_targets.csv',d/'installed.json',d/'packet.json',d/'delivery.json']:
    p['sha256'][path.relative_to(root).as_posix()]=sha(path)
p.update(independent_review='finish_controls, finish_structure and finish_seats inspected 12 families across both seats. All 24 defect and art rows accepted after rechecking 348f774cd3f3. See heelplates_surface.json.',
         integration_review='uv_integrity verified six UE imports, all 432 poses, shared rear actuator, controls, displays, lighting, texture sampling and GPUTime across 64 raw CSVs. UE editor scope only.',
         ue_method='Unreal 5.9.0 build 61469031 offscreen Interchange editor SceneCapture. D3D12 SM5, RTX 5090. See evidence/p4fix/benchmark.json and heelplates_review.json.',
         limitations='Editor only. No live bus, packaged build, physical fit or headset claim. Fitted hood clips upper pilot radar mark. Centered 25 mil sight ring partly masked. Instructor +85 mm clips helmet and MASTER. 18 of 36 proxy thigh overlaps up to 26.29 mm. Fixed pilot GPU p95 and live total frame-time tails require follow-up. See evidence/p4fix/README.md.',
         checks=dict(dimensions='Same GLB transforms, eye datums, envelope and station spacing as the approved source. Only twelve U coordinates differ.',
            silhouette='Bows, trim and dual hinges checked in station-local camera positions at both seats. Raked and closed, intermediate and raised samples.',
            construction='Seating, footwell, guarded switch and optical mounts checked from separate physical origins. No collapsed faces or coincident tub walls.',
            completeness='Both instructor switch banks present. 456 control bindings, 178 instrument entries and 110 lamp channels. One shared canopy drive viewed from behind.',
            motion='30 conflict-free sampled checks including the throttles, guards, breaker pins, pedals, sticks, canopy and handles. Editor poses and analytic sweeps only.',
            materials='24 materials and 31 image maps unchanged. Distinct heel wear. Silvered mirrors are intentional. No opaque sidedness disagreement.',
            texture='The panel light chart abutted two rear heel fields. Eight texels lateral margin now protects both. Vertical alignment and all ten pilot test frames unchanged.',
            authenticity='Reviewed against the assigned F-2 figures, in-scope E3 cockpit studies and owner views. Instrument and seat differences preserved. No reference image used as a map.',
            transitions='One cockpit LOD. Checked motion samples, powered, unpowered and lamp states, day, night and display selector changes.',
            presentation='UE pilot and instructor monitor, eye and lean captures. The locked HTML opened in a fresh Chrome profile with the GLB and control list visible. See evidence/p4fix/browser.png.'),
         members={'F-5F tandem cockpit':dict(manifests=['asset_manifest.toml'],observation='Installed corrected dual cockpit under B01 and B02. See evidence/p4fix/README.md for measured GPU results and retained limitations.')},
         findings=[
             dict(status='accepted',observation='The two original seams and intermediate three-pixel steps are absent. The absolute difference diagnostic marks genuine repairs. All original and expanded regions retained.',evidence='evidence/p4fix/rim_audit.json, evidence/p4fix/contact and heelplates_surface.json'),
             dict(status='accepted',observation='Rerendered the forward-positioned rear rail diagnostics from the actual rear station. All 432 physical camera origins agree with station offsets.',evidence='heelplates_review.json and evidence/p4fix/frame_inventory.json'),
             dict(status='accepted',observation='23 triangles remain, causing the expected warning. Pilot and instructor live medians rose 0.09310 and 0.16295 ms.',evidence='evidence/p4fix/installed.json and evidence/p4fix/benchmark.json'),
             dict(status='deferred',required=False,observation='The pilot fixed-mirror p95 rose 0.9526 ms with outliers in one series. Live total frame-time tails rose as well.',impact='The median GPU target alone does not establish pacing or VR comfort.',owner='Track B performance validation',next_action='Recheck pacing with isolated clocks in the receiver before claiming runtime performance. No budget reductions.'),
             dict(status='deferred',required=False,observation='Sight occlusion, high rear helmet position, hypothetical thigh contact and shadow pattern at FLAPS remain viewing or fit limits.',impact='Do not extrapolate from this editor fixture to occupied tracked VR.',owner='Track B family fit',next_action='Test the actual receiver head and leg envelopes, hood, shadow behavior and live input before adopting camera offsets.')
         ])
(root/'production_review.json').write_bytes((json.dumps(p,indent=2)+'\n').encode())
print('Registered for the owner decision',key,len(p['ue_captures']))
