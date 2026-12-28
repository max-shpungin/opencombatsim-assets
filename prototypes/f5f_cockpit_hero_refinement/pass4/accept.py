# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 4. Native monitor scans, inspection views and transient B05 display samples."""
import os,sys
from pathlib import Path
from hashlib import sha256
here=Path(__file__).resolve()
p=here.parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(p))
if not os.environ.get('OCS_HERO_PASS'):
    sys.argv+=['--study','--sample']
import pass3 as view
view.__file__=str(here)
import json,math
view.PREFIX='p4_'
controls=os.getenv('OCS_HEEL_GUARD')=='controls'
clean=os.getenv('OCS_HEEL_GUARD')=='clean'
repeat=controls or clean or os.getenv('OCS_HEEL_GUARD')=='u'
archive=p/('evidence/p4controls' if controls else 'evidence/p4satin' if clean else 'evidence/p4fix' if repeat else 'evidence/p4')
view.GLB=p/'f5f_2seat.glb' if controls else view.OUT/('clean.glb' if clean else 'heelwidth.glb' if repeat else 'fillet.glb')
view.EXPECTED=json.loads((archive/'change.json' if repeat else p/'pass3_approval.json').read_bytes())['candidate_sha256']
assert sha256(view.GLB.read_bytes()).hexdigest()==view.EXPECTED
dest=archive/'views'/view.EXPECTED[:12]
if '--probes' in sys.argv:os.environ['OCS_P4_PROBES']='1'
probe_run=os.environ.get('OCS_P4_PROBES')=='1'
if probe_run:
    view.PREFIX='probe_'
    dest=archive/'supplement2'
dest.mkdir(parents=True,exist_ok=True)
if controls:
    view.OUT=dest
    if (dest/'index.json').exists():raise RuntimeError("Captured series already exists")
native='monitor qhd wide eye hood eyeL eyeR leanL leanR high70 high85'
close='face40 port40 right40 stick40 scope40'
stroke='regulator starters flapWindow toePull release'
plan=dict(day=native+' '+close+' sweepL sweepC sweepR',night=native+' '+close,
          dim='monitor',cold='monitor scope40',allLamps='monitor annunciators',
          bench='sillL sillR pin throttle frame web crownPad throttleDetail tdc paddles contact arch archRim gear hook switchFoot knee outerFoot shoulder palm socket cabL cabR pedestal uhf oxygen gearSide lamps camera slot regulator caution buckleDetail rearface back stay postL postR webRear',
          firstStop=stroke,centerStroke=stroke,lastStop=stroke,
          mid='knuckle portStay',raised='knuckle portStay',closed='knuckle portStay',
          )
if probe_run:
    plan=dict(day='monitor hood padCheck',night='monitor hood',rake='padCheck',
              **{k:'monitor scope40' for k in ('dm','dg','lc1','lc2','lost','manual','off')})
view.witness.plan=lambda test:plan
baseposes=view.witness.poses
def poses(seat,test,tag):
    d={**view.coverage_views.joins(seat),**baseposes(seat,test,tag)}
    d['padCheck']=((-101,364,-223),(-313,669,-192),48)
    d.update(throttleDetail=((-110,328,-310),(-335,345,-453),54),
        gearSide=((-133,297,-248),(-321,588,-283),48),
        buckleDetail=((-145,349,-402),(-36,80,-729),40),
        webRear=((100,419,21),(0,-110,-150),48))
    for name in ('qhd','wide','high70','high85','sweepL','sweepC','sweepR'):
        d[name]=((0,0,0),(0,600,0),76)
    for name,aim,direction in [('face40',(-140,682,-272),(48,-381,106)),
        ('port40',(-335,393,-441),(237,-120,313)),('right40',(345,262,-452),(-240,-100,305)),
        ('stick40',(0,225,-471),(152,248,269)),('scope40',(0,689,-302),(0,-390,50))]:
        if probe_run and name=='scope40':aim=(127,689,-292) if seat else (16,689,-320)
        origin=tuple(a+400*u/math.hypot(*direction) for a,u in zip(aim,direction))
        d[name]=(origin,aim,53)
    return d
view.witness.poses=poses
for tag,group in plan.items():
    for seat in (0,1):
        missing=set(group.split())-set(poses(seat,True,tag))-set('monitor eye eyeL eyeR hood leanL leanR'.split())
        assert not missing,(tag,seat,missing)
if os.getenv('OCS_HERO_PASS'):
    import unreal as ue
    import inspection_editor as rig,inspection_displays as disp
    import surfaces,instruments
    from ue_materials import Graph
    from ue_shading import spatial
    def fixture():
        # Keep the combiner-bound appearance test separate from the flight material.
        # Illustrative offsets only. No flight data or aiming computation.
        g=Graph(unlit=True,blend=ue.BlendMode.BLEND_ALPHA_COMPOSITE)
        spatial(g)
        for key in ('Gain','Az','El','Locked'):g.param(key,0.)
        g.assign(g.custom("""
            float3 v=normalize(PositionCM-CameraCM);
            float2 p=v.yz/max(v.x,.01)-float2(Az,El);
            float r=length(p), w=max(.0001,.55*fwidth(r));
            float rim=1.-smoothstep(.00022,.00022+w,abs(r-tan(.025)));
            float dotMark=1.-smoothstep(.001,.001+w,r);
            float a=atan2(p.x,-p.y);
            float ticks=(1.-smoothstep(.00028,.00028+w,abs(sin(6.*a))*r/6.))
                        *step(.025,r)*step(r,.029)*step(0.,a);
            float arc=step(0.,a)*step(a,1.9)*(1.-smoothstep(.001,.001+w,abs(r-.021)));
            float2 q=abs(p-float2(.030,.017));
            float mark=1.-smoothstep(.00045,.00045+w,abs(q.x+q.y-.004));
            float ink=max(max(rim,dotMark),max(ticks,Locked*max(arc,mark)));
            return float3(.001,.005,.006)+float3(1.,.31,.024)*ink*Gain;
        ""","PositionCM CameraCM Az El Locked Gain"),"EMISSIVE_COLOR")
        g.assign(g.node("Constant",r=.085),"OPACITY")
        return g.compile()
    lens=rig.view
    def camera(key,seat,offset,pitch,fov,size,yaw):
        pose=key.split('_')[-1][:-1]
        if probe_run and pose=='hood':offset=(0,0,50 if seat else 18)
        if pose in ('qhd','wide','high70','high85','sweepL','sweepC','sweepR'):
            h=50 if seat else 18
            if pose.startswith('high'):h=int(pose[-2:])
            offset=(0,0,h)
            pitch,fov=(-16,74) if seat else (-14,76)
            size={'qhd':(2560,1440),'wide':(3440,1440)}.get(pose,(1920,1080))
            yaw={'sweepL':-21,'sweepC':-15,'sweepR':-9}.get(pose,0)
        lens(key,seat,offset,pitch,fov,size,yaw)
    rig.view=camera
    standard=view.coverage_views.configure
    mode={'dm':('MSL',10,2),'dg':('GUNS',5,2),'lc1':('GUNS',5,2),'lc2':('GUNS',5,2),
          'lost':('GUNS',5,1),'manual':('MAN',20,3),'off':('OFF',0,0)}
    def configure(rig,materials,state,tag):
        rig.out=dest
        if tag=='day':
            # One-at-a-time test on the installed material instances.
            probe=instruments.condition('day')
            rig.data['isolated_lamps']=[]
            for cid in sorted(materials.lamps):
                probe.update(lamps=[cid],lamp_power=1.)
                materials.set(probe)
                assert [k for k,m in materials.lamps.items() if m.get_scalar_parameter_value('Level')>.5]==[cid]
                rig.data['isolated_lamps'].append(cid)
            assert len(rig.data['isolated_lamps'])==110
        standard(rig,materials,state,tag)
        if tag not in mode:return
        label,scale,trace=mode[tag]
        state.update(instruments.condition('cold' if not trace else 'day'))
        if tag in ('manual','off'):
            state['values']['reticle_mils']=40
            state['controls']['sight_reticle_depr_knob']=.4
        if tag=='manual':
            state['mode']='MAN'
            state['values']['reticle_mils']=40
            state['controls'].update(sight_mode_selector=1.,sight_reticle_depr_knob=.4)
        state.update(display=label,scale=scale,trace=trace)
        lamps=set(state['lamps'])
        lamps.difference_update(disp.MODE)
        lamps={k for k in lamps if 'radar_scale_' not in k}
        if trace:
            lamps.update(k for k,v in disp.MODE.items() if v==label or (v=='DF' and tag in ('dm','dg')))
            for prefix in ('','rear_'):
                lamps.add(prefix+'radar_scale_'+str(scale)+'_lamp')
                if trace==2:lamps.update([prefix+'radar_lock_on_lamp',prefix+'radar_in_range_lamp'])
                state['controls'][prefix+'radar_range_knob']={5:0.,10:.3333,20:.6667}[scale]
        state['lamps']=sorted(lamps)
    view.coverage_views.configure=configure
    original=view.witness.installed
    def installed(rig,state):
        original(rig,state)
        tag=state['name']
        if tag not in mode:return
        if tag=='dm':
            rig.test_sight=rig.cockpit['OpticalSight_CombinerGlass'].create_dynamic_material_instance(0,fixture())
            ue.AutomationLibrary.finish_loading_before_screenshot()
        rig.test_sight.set_scalar_parameter_value('Gain',3.5*state['intensity'])
        az,el={'dm':(0.,-.009),'dg':(.011,-.009),'lc1':(.013,-.01),'lc2':(.006,-.009),
               'manual':(0.,-.04),'lost':(.004,-.013),'off':(0.,0.)}[tag]
        values=dict(Az=az,El=el,Locked=float(state['trace']==2))
        for k,v in values.items():
            rig.test_sight.set_scalar_parameter_value(k,v)
            assert abs(rig.test_sight.get_scalar_parameter_value(k)-v)<.00001
        state['synthetic_sight']=values
        state['selector']=state['mode']
        # These selector detents are absent in the three-state day/night fixture.
        if tag in ('lc1','lc2','lost'):
            a=-60. if tag=='lc1' else -90.
            c=rig.cockpit['SightMode_Dial']
            c.add_local_rotation(ue.Rotator(pitch=a+30.),False,True)
            assert abs(c.get_forward_vector().z-math.sin(math.radians(a)))<.0001
            state['selector_delta_from_MSL']=a+30.
            state['mode']=state['selector']='A/A1' if tag=='lc1' else 'A/A2'
            state['controls']['sight_mode_selector']=.5 if tag=='lc1' else .75
    view.witness.installed=installed
    regular=surfaces.Surfaces.set
    def apply(self,state,reflect=True):
        regular(self,state,reflect)
        if 'trace' not in state:return
        for mid in self.scopes:mid.set_scalar_parameter_value('State',float(state['trace']))
        active=sorted(k for k,m in self.lamps.items() if m.get_scalar_parameter_value('Level')>.01)
        assert active==state['lamps']
        state['active']=active
    surfaces.Surfaces.set=apply
    view.capture()
else:
    view.launch()
    run=json.loads((view.OUT/(view.PREFIX+'run.json')).read_bytes())
    assert set(run['frames'])=={f'{view.PREFIX}{t}_{v}{j}' for t,poses in plan.items() for v in poses.split() for j in (0,1)}
    if probe_run:
        for tag in ('day','night'):
            for seat in (0,1):
                a,b=[run['frames'][f'probe_{tag}_{name}{seat}'].copy() for name in ('hood','monitor')]
                assert a.pop('hood') and not b.pop('hood') and a==b
    images={k:sha256((dest/(k+'.png')).read_bytes()).hexdigest() for k in run['frames']}
    (dest/'index.json').write_bytes(json.dumps(dict(model=view.EXPECTED,images=images,capture=run),indent=2).encode())
    (dest/'import.json').write_bytes((view.OUT/(view.PREFIX+'import.json')).read_bytes())
