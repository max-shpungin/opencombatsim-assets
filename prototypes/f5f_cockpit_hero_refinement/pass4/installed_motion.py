# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-5F actuator reference in local glTF degrees and mm. No display or flight logic.

Uses P11 INSTRUMENTS and motion audit conventions. A command acts on the
authored pose, not on the last transform or a previous slider event.
"""
from pathlib import Path
import hashlib, json, math, sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parents[1]/'tools/blender/f5e_cockpit'))
import f2_kinematics as canopy
GLB=ROOT/'f5f_2seat.glb'
OUT=ROOT/'evidence/p4controls'
SHA=json.loads((OUT/'change.json').read_bytes())['candidate_sha256']
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(GLB)==SHA
raw=GLB.read_bytes()
doc=json.loads(raw[20:20+int.from_bytes(raw[12:16],'little')])
nodes={n['name']:n for n in doc['nodes']}
meta={k:n.get('extras',{}) for k,n in nodes.items()}
names={e['ocs_control_id']:k for k,e in meta.items() if 'ocs_control_id' in e}
controls={cid:meta[k] for cid,k in names.items()}
drivers=('ocs_canopy_driver','ocs_slide_driver','ocs_grip_driver')
parts=[k for k,e in meta.items() if 'ocs_control_id' in e or any(d in e for d in drivers)]
assert len(controls)==456 and len(parts)==469
def nums(e,key):
    return [float(x) for x in e.get('ocs_'+key,'').split(',') if x]
def stops(e):
    values=nums(e,'stops')
    if values:return values
    if e['ocs_control_kind'].startswith('toggle') or e['ocs_sound_profile']=='rotary_detent':
        return nums(e,'detents')
    return []
def short(cid):
    return cid.removeprefix('front_').removeprefix('rear_')
def rest(cid):
    e=controls[cid]
    if 'ocs_alias_of' in e:
        return 0. if 'ocs_alias_values' in e else rest(e['ocs_alias_of'])
    for key in ('ocs_rest','ocs_spring_rest'):
        if key in e:return e[key]
    if short(cid).startswith(('toe_brake','ejection_handgrip')):return 0.
    if e['ocs_control_kind'] in ('axis_lever','rotary','toggle_3pos'):return .5
    return 0.
home={x:rest(x) for x in controls}
def command(cid,v):
    """Isolated case including required preconditions for dependent parts."""
    e=controls[cid]
    if 'ocs_alias_of' in e:
        if 'ocs_alias_values' in e:v=nums(e,'alias_values')[int(v)]
        return command(e['ocs_alias_of'],v)
    args={cid:v}
    if 'ocs_linked_control' in e:args[e['ocs_linked_control']]=v
    if 'ocs_grip_required' in e:args.update(command(e['ocs_grip_required'],1.))
    if 'ocs_release_catch' in e:args[e['ocs_release_catch']]=1.
    if 'ocs_unlock_mm' in e:args[e['ocs_coaxial']]=1.
    if 'ocs_lift_id' in e and v<e['ocs_idle_stop']:args[e['ocs_lift_id']]=1.
    if 'ocs_branch_id' in e:args[e['ocs_branch_id']]=nums(e,'branch_stops')[stops(e).index(v)]
    if 'ocs_branch_of' in e:
        parent=e['ocs_branch_of']
        args[parent]=stops(controls[parent])[nums(controls[parent],'branch_stops').index(v)]
    pre='rear_' if e['ocs_seat_id'] else ''
    if e.get('ocs_chute_stage',0)>1:args[pre+'drag_chute_handle']=1.
    if e.get('ocs_chute_stage')==3:args[pre+'drag_chute_twist']=1.
    if cid==canopy.BOTH:args.update({canopy.FORE:v,canopy.REAR:v})
    if cid==canopy.REAR:args[canopy.BOTH]=v
    for hood,lock in ((canopy.FORE,'canopy_lever'),(canopy.REAR,'rear_canopy_lever')):
        if args.get(hood):args[lock]=1.
    if short(cid)=='oxygen_diluter_lever':args[pre+'oxygen_supply_lever']=1.
    if short(cid)=='oxygen_supply_lever' and v==0:args[pre+'oxygen_diluter_lever']=1.
    return args

def pose(k,values):
    e=meta[k]
    delta=[0.,0.,0.]
    axis=0
    deg=0.
    if 'ocs_slide_driver' in e:
        delta[2]=e['ocs_draw_mm']*values[e['ocs_slide_driver']]
    if 'ocs_canopy_driver' in e:
        return 0,math.degrees(canopy.turn(k,38.*values[e['ocs_canopy_driver']])),delta
    if 'ocs_grip_driver' in e:
        f=max(0.,(63*values[e['ocs_grip_driver']]-12.)/51.)
        return 0,f*41.,delta
    cid=e.get('ocs_control_id')
    if not cid or e.get('ocs_alias_of') or e['ocs_control_kind']=='indicator_lamp':
        return axis,deg,delta
    role=e['ocs_control_kind']
    name=short(cid)
    v=values[cid]
    if 'ocs_travel_m' in e:
        return 0,0.,[1000*v*x for x in e['ocs_travel_m']]
    if name=='flap_thumb_switch':
        forward=8.4*(v-.5)
        return 0,0.,[0.,forward*math.tan(math.radians(-16.)),-forward]
    if 'ocs_pull_mm' in e:return 0,0.,[0.,e['ocs_pull_mm']*v,0.]
    # The approved B-8 and speed-brake subassemblies are already Y-up.
    native=name.startswith(('stick_','trim_')) or e.get('ocs_axis_frame')=='glTF'
    axis=('xyz' if native else 'xzy').index(e['ocs_axis'])
    sign=-1 if axis==2 and not native else 1
    if 'ocs_travel_mm' in e:delta[axis]=sign*v*e['ocs_travel_mm']
    elif 'ocs_gate_deg' in e:deg=nums(e,'gate_deg')[stops(e).index(v)]
    elif 'ocs_stops_deg' in e:deg=e['ocs_pointer_deg']-nums(e,'stops_deg')[stops(e).index(v)]
    else:
        datum=e.get('ocs_shape_rest',.5)
        if role in ('guard','momentary') or name.startswith(('toe_brake','gear_handle','canopy_lever','ejection_handgrip')):
            datum=0.
        flipped=role=='toggle_2pos' and axis==0 and name!='canopy_lever'
        flipped|=name in ('flap_lever','throttle_l','throttle_r','radar_tdc_slew_cap')
        deg=(v-datum)*sign*e.get('ocs_direction',-1 if flipped else 1)*e['ocs_range_deg']
    return axis,deg,delta

def witnesses(cid):
    e=controls[cid]
    if e.get('ocs_alias_of'):return witnesses(e['ocs_alias_of'])
    if e.get('ocs_chute_stage'):
        key=('Rear_' if e['ocs_seat_id'] else '')+'DragChute_Release'
        return [key,names[cid]] if names[cid]!=key else [key]
    if cid==canopy.BOTH:return [canopy.PILOT,canopy.AFT]
    if cid==canopy.FORE:return [canopy.PILOT]
    if cid==canopy.REAR:return [canopy.AFT]
    return [names[cid]]
def samples(cid):
    e=controls[cid]
    if e.get('ocs_alias_of'):
        if 'ocs_alias_values' in e:return [0.,1.]
        return samples(e['ocs_alias_of'])
    values=stops(e)
    if values:return values
    if e['ocs_control_kind']=='indicator_lamp':return [0.,1.]
    return [0.,.25,.5,.75,1.]
def affected(args):
    return sorted(set([names[c] for c in args]+[k for k in parts if any(meta[k].get(d) in args for d in drivers)]))
def cases():
    for cid in sorted(controls):
        for v in samples(cid):
            args=command(cid,v)
            yield cid,v,args,sorted(set(witnesses(cid)+affected(args)))
if __name__=='__main__':
    for k in parts:pose(k,home)
    for cid,v,args,active in cases():
        for k in active:pose(k,{**home,**args})
    print(len(controls),len(parts),len(list(cases())))
