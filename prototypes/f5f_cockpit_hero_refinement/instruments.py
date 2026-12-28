# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Deterministic editor samples using the installed calibration curves. No aircraft model."""
import json
import math


def condition(name):
    power = name != 'cold'
    low = name in ('dim', 'night', 'unlit')
    gain = dict(cold=0., day=0., unlit=0., dim=.30, night=1.)[name]
    mode = 'OFF' if not power else 'MAN' if low else 'MSL'
    # Synthetic test indications. Cold is a bus cut with trapped/retained mechanical
    # readings, not a parked-aircraft or engine shutdown simulation.
    v = dict(airspeed_kt=378 if low else 332, mach=.66 if low else .58,
             rpm_left_pct=86.4 if low else 72.3, rpm_right_pct=87.6 if low else 73.5,
             egt_left_c=584 if low else 490, egt_right_c=590 if low else 502,
             flow_left_pph=1530 if low else 1150, flow_right_pph=1580 if low else 1210,
             reticle_mils=25 if low else 0, camera_film_ft=23 if power else 0,
             no_film=int(not power), altitude_ft=8340, cabin_ft=4100, vertical_fpm=0,
             pitch_deg=0, standby_pitch_deg=0, distance_nm=47, course_deviation=0,
             alpha_off=int(not power), attitude_off=int(not power), pneumatic=int(not power),
             standby_attitude_off=int(not power), hsi_off=int(not power), hsi_range_flag=int(not power))
    scale = 20 if low else 10
    lamps = set()
    for prefix in ('', 'rear_'):
        lamps.update(prefix + k for k in (f'radar_scale_{scale}_lamp','aoa_onspeed_lamp',
                      'master_caution_btn', 'caution_lamp_l_oil'))
    lamps.update(('fcr_lamp','fire_warning_l_lamp','rear_fire_l_lamp',
                  'rear_manual_lamp' if low else 'rear_fcs_lamp'))
    levels = dict(flight=.59*gain, engine=.68*gain, console=.48*gain,
                  sight=.48*gain, compass=.68*gain)
    intensity = (.27 if low else 1.) if power else 0.
    knobs = dict(sight_mode_selector={'OFF':0.,'MSL':.25,'MAN':1.}[mode],
                 sight_reticle_depr_knob=v['reticle_mils']/100, sight_reticle_int_knob=intensity,
                 batt_master_sw=float(power), generator_l_sw=1. if power else .5,
                 generator_r_sw=1. if power else .5, armt_light_knob=levels['sight'],
                 compass_light_sw=float(gain>0))
    for prefix in ('','rear_'):
        knobs.update({prefix+k:f for k,f in dict(
            lighting_console_knob=levels['console'], lighting_flt_instr_knob=levels['flight'],
            lighting_eng_instr_knob=levels['engine'], lighting_flood_knob=.22*gain,
            radar_mode_knob=.6667 if power else 0., radar_range_knob=.6667 if low else .3333,
            radar_bright_knob=intensity, radar_scale_knob=intensity).items()})
    return dict(name=name, power=power, mode=mode, scale=scale if power else 0,
                ambient=.095 if low else 1., levels=levels, intensity=intensity,
                lamp_power=(.35 if low else 1.65) if power else 0.,
                lamps=sorted(lamps) if power else [], values=v, controls=knobs)


def sample(spec, values):
    inputs = spec['inputs']
    def read(key):
        lo, hi, default = inputs[key]
        x = values.get(key, default)
        assert lo <= x <= hi, (key, x)
        return x
    turn = scroll = x = z = 0.
    for key, points in spec.get('angle', []):
        def curve(v):
            for (a, b), (c, d) in zip(points, points[1:]):
                if a <= v <= c:
                    return b+(v-a)*(d-b)/(c-a)
            raise ValueError((key, v))
        turn += curve(read(key))-curve(inputs[key][2])
    if 'v' in spec:
        key, step, divisor, mod = spec['v']
        def digit(v):
            return math.floor((v+1.e-7)/divisor)%mod if divisor else v
        a = read(key)+(read(spec['v_trim']) if 'v_trim' in spec else 0.)
        scroll = step*(digit(a)-digit(inputs[key][2]))
    if 'slide' in spec:
        key, distance, offset = spec['slide']
        a = math.radians(turn+offset)
        delta = (read(key)-inputs[key][2])*distance
        x, z = delta*math.cos(a), -delta*math.sin(a)
    return -turn, scroll, x, z


def rotation(e, fraction):
    axis = e['ocs_axis']
    if 'ocs_stops_deg' in e:
        stops = [float(x) for x in e['ocs_detents'].split(',')]
        degrees = [float(x) for x in e['ocs_stops_deg'].split(',')]
        angle = e['ocs_pointer_deg']-degrees[stops.index(fraction)]
    else:
        delta = fraction-e.get('ocs_shape_rest',.5)
        angle = e.get('ocs_direction',-1)*delta*e['ocs_range_deg']
    # Blender y-forward becomes -Z glTF, hence UE pitch. Blender z becomes
    # glTF Y and UE yaw with reversed positive direction.
    return {'x':'roll','y':'pitch','z':'yaw'}[axis], -angle if axis=='z' else angle


class Instruments:
    def __init__(self, rig):
        self.controls = {}
        self.instruments = {}
        for n in rig.scene.doc['nodes']:
            e = n.get('extras', {})
            if 'ocs_instrument' in e or 'ocs_control_id' in e:
                c = rig.cockpit[n['name']]
                if 'ocs_control_id' in e:
                    self.controls[e['ocs_control_id']] = (c,e,c.relative_rotation.copy())
                if 'ocs_instrument' in e:
                    self.instruments[n['name']] = (c,json.loads(e['ocs_instrument']),
                                                     c.relative_location.copy(),c.relative_rotation.copy())
        assert len(self.instruments)==178 and len(self.controls)==456

    def apply(self, state, materials):
        import unreal as ue
        result = {}
        for key,f in state['controls'].items():
            c,e,home = self.controls[key]
            field,angle = rotation(e,f)
            c.set_relative_rotation(home,False,True)
            c.add_local_rotation(ue.Rotator(**{field:angle}),False,True)
            if key=='sight_mode_selector':
                expected = 60.-{'OFF':60.,'MSL':30.,'MAN':-60.}[state['mode']]
                assert abs(angle+expected)<1.e-3
                # The static index is stamped into the pointer at -60 degrees.
                assert abs(c.get_forward_vector().z-math.sin(math.radians(angle)))<.0001, (angle,home,c.relative_rotation,c.get_forward_vector())
        for name,(c,spec,pos,home) in self.instruments.items():
            angle,scroll,x,z = sample(spec,state['values'])
            if 'angle' in spec and not spec.get('axis'):
                c.set_relative_rotation(ue.Rotator(pitch=angle),False,True)
                assert abs(c.get_forward_vector().z-math.sin(math.radians(angle)))<.0001, name
            elif spec.get('axis'):
                assert not angle, name
            if 'slide' in spec:
                p = ue.Vector(pos.x+.1*x,pos.y,pos.z+.1*z)
                c.set_relative_location(p,False,True)
                assert abs(c.relative_location.x-p.x)+abs(c.relative_location.z-p.z)<1.e-4
            if 'v' in spec:
                materials[name].set_scalar_parameter_value('Scroll',scroll)
            if any(k in state['values'] for k in spec['inputs']):
                result[name] = [round(v,8) for v in (angle,scroll,x,z)]
        for prefix in ('','Rear_'):
            needle,window,card = [result[prefix+k][0] for k in
                                  ('Needle_Airspeed_0','Dial_Airspeed_Window','Dial_Airspeed_Mach')]
            assert abs(needle-window)<1.e-5
            assert abs((card-window)-180*(state['values']['mach']-.62))<1.e-5
        for key,row in result.items():
            if 'Rear_'+key in result:
                assert row==result['Rear_'+key],key
        return result
