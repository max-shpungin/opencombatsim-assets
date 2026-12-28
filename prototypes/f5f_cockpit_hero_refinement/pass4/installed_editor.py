# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Installed F-5F travel and mounted contact views, using the Pass 4 UE rig."""
import json, os, sys
from pathlib import Path
HERE=Path(__file__).resolve()
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE.parent),str(HERE.parents[1])]
import installed_motion as m
if not os.environ.get('OCS_HERO_PASS'):sys.argv+=['--study','--sample']
import pass3 as view
view.__file__=str(HERE)
view.GLB=m.GLB
view.EXPECTED=m.SHA
view.PREFIX='ctrl_'
replay=os.environ.get("OCS_CONTROL_REPLAY")=="1"
view.OUT=m.OUT/('replay' if replay else 'ue')
if not os.environ.get('OCS_HERO_PASS') and (view.OUT/'freeze.json').exists():
    raise RuntimeError('Preserve the frozen evidence. Choose a fresh output directory.')
view.OUT.mkdir(parents=True,exist_ok=True)

def poses(seat,trial,tag):
    shift=59*seat
    x=-264 if seat else -302
    y=-393 if seat else -405
    return {
        'dials':((-55+shift,402,-172),(-140+shift,682,-207),40),
        'index':((-98+shift,489,-203),(-183.9+shift,685,-230.1),16),
        'vent':((184,397,-338),(383,650,-489+5*seat),31),
        'ventHigh':((274,507,-333),(384,659,-490+5*seat),30),
        'radioTop':((-311,192,-287),(-325,190,-510),29),
        'switchSide':((-216,548,-499),(y,655,-564+9*seat),21),
        'chute':((-48,417,-226),(x,558,-213),61),
        'selector':((-116,365,-363),(-180,676,-430),22) if not seat else
                   ((-110,367,-288),(-194,676,-421),26),
        'guard':((-123,439,-363),(-27,668,-426),29),
        'press':((-83,619,-412),(-27,670,-427),20),
        'switch':((-209,468,-442),(y,675,-571+9*seat),26),
        'radio':((-188,110,-358),(-325,190,-506),31),
    }

def scene_args(tag):
    args={}
    positions={'home':0,'first':1,'second':2,'third':3}
    if tag in positions:
        i=positions[tag]
        args['external_stores_knob']=m.stops(m.controls['external_stores_knob'])[i]
        args['rear_comm_nav_override_guard']=float(i!=0)
        args['rear_comm_nav_override_sw']=float(i==2)
        for pre in ('','rear_'):
            for key,v in dict(adi_pitch_trim_knob=[.5,.25,.62,.95][i],
                    airspeed_index_knob=[1/11,.42,.68,1.][i],
                    cabin_air_azimuth=[.5,.75,.14,.14][i],
                    cabin_air_tilt=[.6,.6,.6,1.][i],
                    cabin_air_flow=[1.,1.,1.,0.][i],
                    drag_chute_handle=float(i>=1),drag_chute_twist=float(i>=2),
                    drag_chute_release=float(i==3),
                    fuel_shutoff_l_guard=float(i>=1),
                    fuel_shutoff_l_sw=float(i!=2),
                    uhf_preset_chart_guard=float(i>=1),
                    uhf_preset_set_btn=float(i==2),
                    radar_range_knob=[0.,.3333,.6667,1.][i],
                    radar_mode_knob=[0.,.3333,.6667,1.][i]).items():args[pre+key]=v
    if tag.startswith('spin'):
        for pre in ('','rear_'):
            args[pre+'cabin_air_azimuth']=int(tag[4:])/100.
            args[pre+'cabin_air_tilt']=1.
    return args

plan=dict(home='dials index vent chute selector guard switch radio',
          first='dials index vent chute selector guard press switch radio',
          second='dials index vent chute selector guard press switch radio',
          third='dials index vent chute selector guard press switch radio')
for tag in list(plan):
    plan[tag]+=' radioTop switchSide ventHigh'
for v in [0,12,25,37,50,62,75,87,100]:
    plan['spin'+str(v)]='ventHigh'
plan['survey']='monitor eye'
if replay:plan=dict(third='ventHigh',survey='monitor')
view.witness.poses=poses
view.witness.plan=lambda trial:plan
def save(name,data):
    (view.OUT/name).write_bytes((json.dumps(data,separators=(',',':'))+'\n').encode())
if os.environ.get('OCS_HERO_PASS'):
    import unreal as ue
    import inspection_editor as editor
    homes={}
    def put(name,values):
        obj=editor.cockpit[name]
        loc,rot=homes[name]
        obj.set_relative_location(loc,False,True)
        obj.set_relative_rotation(rot,False,True)
        axis,deg,(x,y,z)=m.pose(name,values)
        if x or y or z:obj.add_local_offset(ue.Vector(x/10,z/10,y/10),False,True)
        if deg:
            rot=(ue.Rotator(roll=deg),ue.Rotator(yaw=-deg),ue.Rotator(pitch=deg))[axis]
            obj.add_local_rotation(rot,False,True)
    def read(name):
        o=editor.cockpit[name]
        return [editor.scene.position(f()) for f in (o.get_world_location,o.get_forward_vector,
                                                    o.get_up_vector,o.get_right_vector)]
    def sweep(rig,materials,state,tag):
        if homes:return
        for name in m.parts:
            c=rig.cockpit[name]
            homes[name]=(c.relative_location.copy(),c.relative_rotation.copy())
        for name in m.parts:put(name,m.home)
        data=dict(candidate=m.SHA,run=os.environ['OCS_HERO_PASS'],rest={k:read(k) for k in m.parts},samples=[])
        for cid,v,args,active in m.cases():
            values={**m.home,**args}
            for k in active:put(k,values)
            data['samples'].append([cid,v,{k:read(k) for k in active}])
            for k in active:put(k,m.home)
        data['return']={k:read(k) for k in m.parts}
        save('samples.json',data)

    def install(rig,state):
        values={**m.home,**scene_args(state['name'])}
        for k in m.parts:put(k,values)
        save(state['name']+'.json',dict(values=values,world={k:read(k) for k in m.parts}))
    view.coverage_views.configure=sweep
    view.witness.diagnostic=lambda *args:None
    view.witness.installed=install
    view.capture()
else:
    view.launch()
    run=json.loads((view.OUT/'ctrl_run.json').read_bytes())
    assert run['run']==json.loads((view.OUT/'samples.json').read_bytes())['run']
    files={f'ctrl_{t}_{k}{i}' for i in (0,1) for t,q in plan.items() for k in q.split()}
    assert set(run['frames'])==files
    save('freeze.json',dict(candidate=m.SHA,engine=run['engine'],
         files={f.name:m.sha(f) for f in sorted(view.OUT.glob('*')) if f.suffix in ('.png','.json')
                and f.name!='freeze.json'},source={f.name:m.sha(f) for f in (HERE,Path(m.__file__))}))
