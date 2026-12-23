# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Registered tests for the inside of the raised glass and light near the heel."""
from pathlib import Path
import os
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))


def windows():
    from cinema import camera_path,frames
    angles={f'arc{i:03d}':camera_path('arc_open',i/149.) for i in
            (0,9,18,28,36,41,45,50,56,64,74,89,102,117,132,149)}
    angles.update({f'shut{i:03d}':camera_path('arc_closed',i/179.) for i in (0,78,133,179)})
    angles.update({f'seat{i:03d}':dict(frames()['canopy_sweep'],t=t)
                   for i,t in enumerate((.8,1.2,1.6,2.6))})
    for group,keys in [('glass',['bow012_up','bow060_up','bow084_down','sun061_up','panel_up']),
                       ('station',['canopy_R_open','canopy_L_open','overhead']),
                       ('study',['aft_L_open','aft_R_open','glass_rim']),
                       ('compare',['e3_shut','e3_open','crown_open'])]:
        field=base(group)
        for key in keys:
            if key in field:angles[key]=field[key]
    return angles


def shots(group,old=False):
    if group not in ('window_probe','lip_probe'):return base(group,old)
    cases=[('control',0.,0.),('subtle',.55,0.),('full',1.,0.),
           ('fill',1.,.148),('bounce',1.,.31)]
    for key,v in windows().items():
        for test,level,sky in cases:
            records[key+'_'+test]=dict(v,aperture=level,fill=sky)
    return records


def setup(parts):
    from ue_illumination import place
    if any(k in os.environ['F5_GROUPS'] for k in ('lip_probe','edge_probe')):
        import bow_glass as aperture
    else:import aperture
    rig=editor.rig
    ue=rig.ue
    update=aperture.apply(parts)
    c=place(rig.scene,ue.DirectionalLight,ue.DirectionalLightComponent,
             rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm((-810,290,405)),ue.Vector()))
    c.set_light_color(ue.LinearColor(.82,.91,1.,1.))
    c.set_cast_shadows(False)
    c.set_specular_scale(0.)
    seat=parts['EjectionSeat_Front']
    def control(light,direction):
        v=queue.pop(0) if queue else dict(aperture=1.,fill=0.)
        seat.set_visibility(not v.get('hide_seat',False),True)
        update(light,direction,v['aperture'])
        c.set_intensity(v['fill']*light)
    return control


if 'OCS_INSPECT' in os.environ:
    import editor
    import optics
    records={}
    base=editor.shots
    queue=[]
    def prepare(group,old=False):
        from rear_reference import rear_views
        if group=='edge_probe':
            from edge_light import probes
            result=probes()
        else:
            result=rear_views() if group=='rear_reference' else shots(group,old)
        if group in ('window_probe','lip_probe','rear_reference','edge_probe'):queue.extend(result.values())
        return result
    editor.shots=prepare
    optics.apply=setup
elif __name__=='__main__':
    from timed_editor import timed
    assert sys.argv[1:3]==['v8','aircraft']
    assert tuple(sys.argv[3:]) in (('window_probe','rear_reference'),('window_probe',),('lip_probe',),('rear_reference',),('edge_probe',))
    timed('glazing_study.py')
