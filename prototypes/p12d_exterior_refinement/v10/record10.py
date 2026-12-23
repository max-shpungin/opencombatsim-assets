# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Review-only capture index. Kept wholly outside the historic receipt flow."""
from release10 import *
def record():
    def rel(p):return p.relative_to(HERE).as_posix()
    stills=sorted((CD/'UE').glob('*.png'))
    hero=SECOND/'evidence'/'ue5.png'
    put(CD/'UE/ramp_stance.png',hero)
    files=[hero,*stills,*[CD/n for n in NEW],*sorted((CD/'Films').glob('*.mp4'))]
    checks=dict(
      dimensions='14.6808 by 8.128 by 4.064 m overall. Ground track and seven station sockets retained.',
      silhouette='Registered right-side edge 26.5 px, against about 25 to 26 in 08. Oblique cuff location uncertain.',
      construction='Both brake faces solid in 1,800 sampled points each. Returned ribs and a separate seal behind the chute closure.',
      completeness='Single-seat owner exterior, both unmodified track sets, 587 UE stills and thirteen films. No stores or twin seat derivative.',
      motion='Both editor speeds exercised. No hits in selected sweeps. Travel footage cannot establish store interlocks.',
      materials='Same-camera unlit and powered lenses, localized wall hardware, seat grain, worn access lands and retained heat rings. Even upper sheen remains.',
      texture='Handed service maps and independent lower wing. Six interior probe windows are clear at native mip. UV stretch remains in narrow returns.',
      authenticity='08 and owner originals govern. Exact leaf count, access schedule, stowed end face and cockpit legend still need historical confirmation.',
      transitions='Source assembly only. No LOD generation or transitions were authorized.',
      presentation='UE 5.9 editor 61469031. Close, intermediate, spectator, long-lens and animated daylight, fill, rake and dusk evidence. No packaged or headset test.')
    review=dict(task_id='P-12d',passes=3,decision='checkpoint',scope='Owner-directed v10 exterior master for independent Creative Director review only',
       independent_review='Three blind visual specialists, on the form, construction and finish sets respectively. See QA.md and Technical/frozen-first.json, recheck.json and local-check.json. Fixed attachment gaps, lamp position, drain and cover clipping, wing light interference and cable termination. Retests found no new major issue.',
       integration_review='Separate reviewer checked mesh bindings, movement, gearing, jack axes, wheel contact, rotor motion and editor readback. QA.md records partial camera occlusion, timing and runtime limits.',
       ue_method='README.md gives offscreen 5.9 editor commands and exact playback pipeline. Technical/UE and Technical/Replay retain the successful runs.',
       limitations='Open observations below and in CHECKPOINT.md. No signoff, runtime integration or physical VR test. Historic queue pass cap unchanged.',
       ue_captures=[rel(p) for p in [hero,*stills]],sha256={rel(p):digest(p) for p in files},
       checks=checks,members={'F-5E exterior visual refinement':dict(manifests=[rel(CD/'manifest.json')],observation='Owner-directed source-only continuation. See the neutral packet, matched comparisons and QA.md.')},
       findings=[dict(observation=f,status='open',required=True) for f in (
       'Independent Creative Director assessment and decision remain outstanding.',
       'Oblique root placement, specific auxiliary construction and a stowed rear face for 49 remain uncertain.',
       'No complete repair schedule, service panel numbering or radio-call authority for this aircraft.',
       'Even paint response, lens translucence, visibility and inspection lighting limits need director judgement.')])
    dump(HERE/'production_review.json',review)
if __name__=='__main__':record()
