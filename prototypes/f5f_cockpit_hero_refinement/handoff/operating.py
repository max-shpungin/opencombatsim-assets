# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Editor stroke samples on the mounted parts, independent of parent travel."""
import math

STATES={'released':0.,'pushed':1.}
BOTH=('anti_g_test_btn','radar_acq_btn','missile_uncage_switch','microphone_button',
      'chaff_flare_release_button','sight_cage_button','flap_thumb_switch','speed_brake_switch',
      'tacan_test_btn','uhf_tone_btn','uhf_preset_set_btn','emer_all_jett_btn')
SEAT=('weapon_release','nosewheel_steering','pitch_damper_cutoff','stick_trigger',
      'radar_search','hbu_squeeze')
SINGLE=('select_jett_btn','select_jett_pull_btn','master_arm_guard','cabin_press_guard',
        'rear_comm_nav_override_guard','rear_radar_recon_override_guard')
CIDS=tuple(prefix+key for prefix in ('','rear_') for key in BOTH)+tuple(
    prefix+key for prefix in ('front_','rear_') for key in SEAT)+SINGLE
# The file records the two B-8 translations as local glTF XYZ vectors
# in metres. The scalar strokes use local right, forward, up in mm.
# Rotation of a grip or mounting plate belongs to its own component.


def parts(doc):
    result={}
    for item in doc['nodes']:
        extra=item.get('extras',{})
        key=extra.get('ocs_control_id')
        if key in CIDS:
            assert key not in result
            result[key]=(item['name'],extra)
    assert set(result)==set(CIDS),set(CIDS)-set(result)
    return result


def home(rig):
    addresses=parts(rig.scene.doc)
    return {cid:(rig.cockpit[name],e,rig.cockpit[name].relative_location.copy(),
                 rig.cockpit[name].relative_rotation.copy()) for cid,(name,e) in addresses.items()}


def travel(extra,u):
    if 'ocs_travel_m' in extra:
        x,y,z=extra['ocs_travel_m']
        return x*1000*u,-z*1000*u,y*1000*u
    if 'ocs_rail_deg' in extra:
        # hotas_checks.Flight.press follows the slanted rail in YZ
        # of the handle. The lateral axis labels the retaining stem.
        assert extra['ocs_rail_deg']==-16. and extra['ocs_travel_mm']==8.4
        slide=extra['ocs_travel_mm']*(u-.5)
        return 0.,slide,slide*math.tan(math.radians(extra['ocs_rail_deg']))
    if 'ocs_travel_mm' in extra:
        return tuple(extra['ocs_travel_mm']*u if axis==extra['ocs_axis'] else 0.
                     for axis in 'xyz')


def turn(cid,e,u):
    if cid.endswith('speed_brake_switch'):
        assert e['ocs_axis']=='y' and e['ocs_axis_frame']=='glTF'
        return e['ocs_range_deg']*(u-.5)
    assert e['ocs_axis']=='x'
    return (90. if cid.endswith('_guard') else 0.)+e['ocs_range_deg']*(
        u-.5 if cid.endswith('radar_search') else u)


def apply(ue,rig,state,tag,homes):
    u=STATES.get(tag)
    if u is None:
        return
    actual={}
    for cid,(part,e,location,rotation) in homes.items():
        part.set_relative_rotation(rotation,False,True)
        part.set_relative_location(location,False,True)
        cmd=travel(e,u)
        if cmd is None:
            angle=turn(cid,e,u)
            if cid.startswith('rear_') and cid.endswith('_guard'):
                state['aux_angles'][cid[5:]]['total_deg']=angle
            if cid.endswith('speed_brake_switch'):
                part.set_relative_rotation(ue.Rotator(yaw=-angle),False,True)
                actual[cid]=dict(degrees=angle,lateral=rig.scene.position(part.get_forward_vector()))
            else:
                part.set_relative_rotation(ue.Rotator(roll=angle),False,True)
                actual[cid]=dict(degrees=angle,up=rig.scene.position(part.get_up_vector()))
            continue
        origin=part.get_world_location().copy()
        # Interchange carries local X along forward, local Y opposite
        # right, local Z along up, under the cockpit's root rotation.
        axes=(part.get_forward_vector(),part.get_right_vector()*-1.,part.get_up_vector())
        x,y,z=cmd
        delta=(axes[0]*x+axes[1]*y+axes[2]*z)*.1
        part.set_world_location(origin+delta,False,True)
        shift=rig.scene.position(part.get_world_location()-origin)
        actual[cid]=dict(stroke_rfu_mm=cmd,axes=[rig.scene.position(x) for x in axes],
                         observed_fru_mm=[round(v*10,5) for v in shift])
    state['compass_up']=rig.scene.position(rig.cockpit['CompassLight_Front'].get_up_vector())
    state['installed_strokes']=actual
    verify(state,tag,parts(rig.scene.doc))


def verify(state,tag,addresses):
    actual=state['installed_strokes']
    assert set(actual)==set(CIDS)
    u=STATES[tag]
    assert state['controls']['compass_light_sw']==u
    angle=math.radians(17.-34.*u)
    assert math.dist(state['compass_up'],[-math.sin(angle),0.,math.cos(angle)])<.00001
    for cid,q in actual.items():
        e=addresses[cid][1]
        cmd=travel(e,u)
        if cmd is None:
            angle=turn(cid,e,u)
            assert angle==q['degrees']
            a=math.radians(angle)
            if cid.endswith('speed_brake_switch'):
                assert math.dist(q['lateral'],[math.sin(a),math.cos(a),0.])<.00001,(cid,q)
                continue
            assert math.dist(q['up'],[-math.sin(a),0.,math.cos(a)])<.00001,(cid,q)
            continue
        assert tuple(q['stroke_rfu_mm'])==cmd
        axes=q['axes']
        for i,axis in enumerate(axes):
            assert abs(math.hypot(*axis)-1.)<.00001
            for other in axes[:i]:
                assert abs(sum(a*b for a,b in zip(axis,other)))<.00001
        expected=[sum(a*b for a,b in zip(row,cmd)) for row in zip(*axes)]
        assert math.dist(q['observed_fru_mm'],expected)<.001,(cid,expected,q)


def check_frames(model,states):
    # Independent of the editor vectors. Transform exported control
    # axes through the neutral parent chain and compare in world FRU.
    import numpy as np
    addresses=parts(dict(nodes=model.nodes))
    for tag in STATES:
        state=states[tag]
        verify(state,tag,addresses)
        for cid,q in state['installed_strokes'].items():
            if 'axes' not in q:
                continue
            name,_=addresses[cid]
            rotation=model.transforms[name][:3,:3]
            basis=np.array([[1.,0.,0.],[0.,0.,-1.],[0.,1.,0.]])@rotation.T
            fru=basis[:,[2,0,1]]*[-1.,1.,1.]
            assert np.max(abs(fru-q['axes']))<.00001,(name,fru,q)
            assert math.dist(q['observed_fru_mm'],np.array(q['stroke_rfu_mm'])@fru)<.001
