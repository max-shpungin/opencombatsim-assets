# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Prepare the decision record after inspection. Owner approval is deliberately separate."""
import hashlib,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
d=root/'evidence/p4satin'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
key=sha(root/'f5f_2seat.glb')
p=read(root/'production_review.json')
assert p['decision']=='hold' and key==read(d/'change.json')['candidate_sha256']
assert p['pass_approvals'][-1]==read(root/'pass4_approval.json')
assert p['pass_approvals'][-1]['candidate_sha256']==read(d/'change.json')['source_sha256']
assert sha(root/'review_packet.html')==read(d/'packet.json')['sha256']
assert read(d/'delivery.json')['F-5F-Pass-4-Satin-Heel-Plates.glb']['sha256']==key
assert read(root/'satin_surface.json')['candidate_sha256']==key
assert read(d/'frame_inventory.json')['checked_frames']==432
assert read(d/'benchmark.json')['models']['B']==key
assert read(d/'installed.json')['file_bytes']==20736268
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
for path in [root/'asset_manifest.toml',root/'review_packet.html',root/'satin_surface.json',
             root/'satin_review.json',d/'browser.png',d/'F-5F-Pass-4-Satin-Heel-Plates.pdf',d/'benchmark.json',
             d/'rim_audit.json',d/'surface_targets.csv',d/'installed.json',d/'packet.json',d/'delivery.json']:
    p['sha256'][path.relative_to(root).as_posix()]=sha(path)
results=read(d/'benchmark.json')['summary']
front=results['pilot_live']['median_delta']
rear=results['instructor_live']['median_delta']
assert read(root/'satin_surface.json')['integration']['decision']=='accepted'
for path in (d/'change.json',d/'generation.json',d/'frame_inventory.json',d/'review_assets_scan.json',root/'pass4/enamel.py'):
    p['sha256'][path.relative_to(root).as_posix()]=sha(path)
p.update(independent_review='satin_install and satin_seating inspected 12 families across both seats. All 24 defect and art rows accepted after rechecking 956f91f911da. See satin_surface.json.',
         integration_review='satin_systems verified six UE imports, all 432 poses, shared rear actuator, controls, displays, lighting, texture sampling and GPUTime across 64 raw CSVs. UE editor scope only.',
         ue_method='Unreal 5.9.0 build 61469031 offscreen Interchange editor SceneCapture. D3D12 SM5, RTX 5090. See evidence/p4satin/benchmark.json and satin_review.json.',
         limitations='Editor only. No live bus, packaged build, physical fit or headset claim. Fitted hood clips upper pilot radar mark. Centered 25 mil sight ring partly masked. Instructor +85 mm clips helmet and MASTER. 18 of 36 proxy thigh overlaps up to 26.29 mm. Editor-only benchmark. Earlier fixed pilot tail and total frame pacing require separate receiver testing. See evidence/p4satin/README.md.',
         checks=dict(dimensions='Same GLB transforms, eye datums, envelope and station spacing as the approved source. UVs match the returned build. Only the three finish maps differ.',
            silhouette='Bows, trim and dual hinges checked in station-local camera positions at both seats. Raked and closed, intermediate and raised samples.',
            construction='Seating, footwell, guarded switch and optical mounts checked from separate physical origins. No collapsed faces or coincident tub walls.',
            completeness='Both instructor switch banks present. 456 control bindings, 178 instrument entries and 110 lamp channels. One shared canopy drive viewed from behind.',
            motion='30 conflict-free sampled checks including the throttles, guards, breaker pins, pedals, sticks, canopy and handles. Editor poses and analytic sweeps only.',
            materials='24 materials and 31 maps. Four heel inserts use satin enamel with independent gloss and no scuff graphics. Silvered mirrors are intentional. No opaque sidedness disagreement.',
            texture='Compared 20 matched views at both stations, including neutral light, sidelight and shadows off. All four heel inserts are clear of scuffs. Rims and rear UV margins checked.',
            authenticity='Reviewed against the assigned F-2 figures, in-scope E3 cockpit studies and owner views. Instrument and seat differences preserved. No reference image used as a map.',
            transitions='One cockpit LOD. Checked motion samples, powered, unpowered and lamp states, day, night and display selector changes.',
            presentation='UE pilot and instructor monitor, eye and lean captures. The locked HTML opened in a fresh Chrome profile with the GLB and control list visible. See evidence/p4satin/browser.png.'),
         members={'F-5F tandem cockpit':dict(manifests=['asset_manifest.toml'],observation='Installed corrected dual cockpit under B01 and B02. See evidence/p4satin/README.md for measured GPU results and retained limitations.')},
         findings=[
             dict(status='unresolved',observation='Historical screenshots tripped the reference image similarity check. Confirm provenance and resolve all alerts before the production receipt.',evidence='evidence/p4satin/README.md'),
             dict(status='accepted',observation='Max withdrew the earlier scuffed version. The satin replacement preserves the previous UV correction. Four seam checks and 30 rim comparisons passed. All original and expanded regions retained.',evidence='evidence/p4satin/rim_audit.json, evidence/p4satin/contact and satin_surface.json'),
             dict(status='accepted',observation='Rerendered the forward-positioned rear rail diagnostics from the actual rear station. All 432 physical camera origins agree with station offsets.',evidence='satin_review.json and evidence/p4satin/frame_inventory.json'),
             dict(status='accepted',observation=f'23 triangles remain. Pilot and instructor live median differences were {front:+.5f} ms and {rear:+.5f} ms.',evidence='evidence/p4satin/installed.json and evidence/p4satin/benchmark.json'),
             dict(status='deferred',required=False,observation='High-percentile timings varied across earlier launches. See this run and the earlier tests for the separate GPU and frame time tails.',impact='The median GPU target alone does not establish pacing or VR comfort.',owner='Track B performance validation',next_action='Recheck pacing with isolated clocks in the receiver before claiming runtime performance. No budget reductions.'),
             dict(status='deferred',required=False,observation='Sight occlusion, high rear helmet position, hypothetical thigh contact and shadow pattern at FLAPS remain viewing or fit limits.',impact='Do not extrapolate from this editor fixture to occupied tracked VR.',owner='Track B family fit',next_action='Test the actual receiver head and leg envelopes, hood, shadow behavior and live input before adopting camera offsets.')
         ])
(root/'production_review.json').write_bytes((json.dumps(p,indent=2)+'\n').encode())
print('Registered for the owner decision',key,len(p['ue_captures']))
