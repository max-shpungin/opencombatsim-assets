# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Continuous 24 Hz UE inspection shots with explicit source clip, clock and light."""
import math
from angles10 import point, intake
from replay10 import move, route
from views49 import detail
fps=24
movies=('reel50','reeltest','glints','airshow','rotorholds','rotorwalks','turns','lampsweep','testfilm','rigging','switches')
def motion(group):
    if group=='glints':
        presets=detail('joints')
        for tag,label in [('deflector','Gun surround'),('duct_sky_L','Port inlet'),('duct_sky_R','Starboard inlet'),
                  ('bow_L','Windscreen'),('heel_R','Canopy rail'),('step_rake_R','Wing root'),
                  ('flap_L','Leading edge'),('rail_L','Tip rail'),('exhaust_R','Chute housing'),('hot_L','Aft skin')]:
            for dist in (1.5,5.):
                if tag=='deflector':
                    v=point((-.233,5.04,1.46),(-1,.52,.86),dist,34 if dist==1.5 else 25,0.,'hangar',1.84,True)
                else:v=dict(presets[tag+('15' if dist==1.5 else '50')],rig='hangar')
                sign=1 if tag.endswith('R') else -1
                base=label+'  /  '+('%g m'%dist)
                def glint(u,t,v=v,sign=sign,tag=tag):
                    angle=(.10+.8*u)*math.pi
                    d=(sign*math.cos(angle)*760.,math.sin(angle)*550.,410.)
                    if tag.startswith(('flap','step','rail')):d=(sign*410,math.cos(angle)*920,325)
                    if tag.startswith(('exhaust','hot')):d=(math.cos(angle)*810,-590,(-420 if tag.startswith('hot') else 380))
                    return dict(v,direction=d,t=t)
                yield 0.,(3.25 if dist==1.5 else 2.25),base,glint
    if group in ('rotorholds','rotorwalks'):
        for dist in [1.5,3.,5.]:
            for hand,label in [('L','Port'),('R','Starboard')]:
                def swing(u,t,dist=dist,hand=hand):
                    degrees=6. if group=='rotorholds' else 21*(.24*u+.38*(1.-math.cos(math.pi*u)))
                    return intake(hand,dist,'hangar',degrees,t)
                yield 4.875,12.9583333333,label+'  /  '+('%g m'%dist),swing
    if group=='turns':
        for s,e,k in [(0.,3.8333333333,'dolly'),(3.8333333333,8.9583333333,'tyre'),(8.9583333333,13.2083333333,'mains'),(13.2083333333,16.,'pass')]:
            yield s,e,k.title(),lambda u,t,k=k:dict(move('drive_'+k,u,t),clip=1)
    if group in ('airshow','rigging','lampsweep'):
        body=route('surface9')
        systems=route('systems')
        actions=route('actions')
        if group=='airshow':seq=body
        elif group=='rigging':seq=systems[:4]+[actions[i]for i in (5,2,3,6,7,9,11,12,0,1,8,10,13,4)]
        else:seq=systems[4:]
        for s,e,k,label,rate in seq:
            assert rate==1.
            yield s,e,label,lambda u,t,k=k:move(k,u,t)
    if group=='switches':
        for key,label in [('ramp_stance','Stand'),('at_gear','Gear'),('at_plan','Plan'),('near_shut','Canopy')]:
            a=detail('orbit')[key]
            for i,t in [(0,0.),(0,20.),(1,7.5),(0,2.6),(1,14.),(2,.5),(0,0.)]:
                yield 0.,1/fps,label,lambda u,x,i=i,t=t,a=a:dict(a,t=t,clip=i)
def film(group):
    if group in ('reel50','reeltest'):
        from reel50 import film as pair
        return pair(group=='reeltest')
    frames={}
    if group=='testfilm':
        for k in ['glints','airshow','rigging','lampsweep','rotorholds','rotorwalks','turns']:
            for j,(s,e,label,cam) in enumerate(motion(k)):
                v=cam(.5,(s+e)*.5)
                frames[f'testfilm_{k}_{j:02d}']=dict(v,chapter=label)
        return frames
    for j,(s,e,label,cam) in enumerate(motion(group)):
        n=max(1,math.ceil((e-s)*fps-1.e-6))
        for i in range(n):
            v=cam(i/max(1,n-1),s+i/fps)
            frames[f'{group}_{j:02d}_{i:04d}']=dict(v,chapter=label,shot=j,frame=i,rate=fps)
    assert frames,group
    return frames
def install(rig):
    original=rig.snap
    def snap(key):
        if key.split('_')[0] not in movies or key.startswith(('testfilm_','switches_')):
            yield from original(key)
            return
        yield
        for _ in range(4 if key.endswith('_0000') else 1):
            rig.lens.capture_scene()
            rig.ue.RenderingLibrary.read_render_target_pixel(rig.world,rig.target,0,0)
        rig.scene.export_png(rig.world,rig.target,rig.out/(key+'.png'))
        if int(key[-4:])%48==0:rig.ue.log('Inspection film '+key)
    rig.snap=snap
