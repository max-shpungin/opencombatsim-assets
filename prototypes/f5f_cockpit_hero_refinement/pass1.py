# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 1. Run python -B prototypes/f5f_cockpit_hero_refinement/pass1.py from the repo root."""
from hashlib import sha256
import json
from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'/'pass1'
HARNESS = HERE.parent/'ue5_harness'
GLB = HERE.parent/'f5f_b8_grip_rebuild'/'f5f_2seat.glb'
EXPECTED = 'a64dd050fb0ae1bd3a2d3e2e5c4d05496a0ce72d866cead26c1442066c27cdef'
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HARNESS),str(HERE.parents[1]/'tools/proto')]


def get_mounts():
    # P-11 extraction uses pre-batch names. Resolve the same triangles on
    # this GLB in memory, without loading the unbatched cockpit.
    sys.path.insert(0,str(next(HERE.parent.glob('p11_*'))))
    from instrument_audit import Export
    from flood_mounts import mounts
    model = Export(GLB.read_bytes(),read_art=False)
    for part in model.parts:
        if part.node.startswith('CockpitTub_') and part.material=='F2_hardware_Paint_PBR':
            part.material='F-2 hardware'
        if part.node.endswith('_Panels') and part.material=='E3_shell_Paint_PBR':
            part.material='F5E | Gull gray - castings and trim'
    return mounts(model)['fixed']


def launch():
    from ue5_env import resolve_ue5_root
    OUT.mkdir(parents=True,exist_ok=True)
    assert sha256(GLB.read_bytes()).hexdigest()==EXPECTED
    (OUT/'mounts.json').write_text(json.dumps(get_mounts()))
    args = [resolve_ue5_root()['editor_cmd'],str(HARNESS/'OCSParity.uproject'),
            '-ExecutePythonScript='+str(Path(__file__).resolve()),'-RenderOffscreen','-unattended',
            '-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog','-stdout',
            '-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics']
    key = os.urandom(8).hex()
    with (OUT/'ue.log').open('wb') as log:
        subprocess.run(args,env=dict(os.environ,OCS_INSPECT=str(OUT),OCS_HERO_PASS=key),
                       stdout=log,stderr=subprocess.STDOUT,timeout=1200,check=True)
    data = json.loads((OUT/'run.json').read_bytes())
    report = json.loads((OUT/'editor.json').read_bytes())
    assert data['run']==key and report['sha256']==EXPECTED==sha256(GLB.read_bytes()).hexdigest()
    assert not report['errors'] and not report['interchange_sides']['mismatches']
    assert b'Failed to compile Material' not in (OUT/'ue.log').read_bytes()
    print(data['engine'],len(report['bindings']),len(data['frames']),EXPECTED)


def capture():
    import unreal as ue
    import inspection_editor as rig
    from ue_materials import slots
    from instruments import Instruments,condition
    from surfaces import Surfaces,SUN,runway,floodlights
    scene = rig.scene
    scene.source,scene.raw = GLB,GLB.read_bytes()
    scene.doc = json.loads(scene.raw[20:20+int.from_bytes(scene.raw[12:16],'little')])
    rig.initialize(cockpit_only=True)
    for name,c in rig.models.items():
        c.set_visibility(name!='E3_RubberHood')
    rig.plane.set_actor_location(ue.Vector(0,0,-6000),False,True)
    rig.asphalt = runway(rig)
    parts = list(slots(scene.doc,rig.cockpit))
    mirrors = rig.Mirrors(scene,rig.cockpit)
    materials = Surfaces(rig,parts)
    floods = floodlights(rig,json.loads((OUT/'mounts.json').read_bytes()))
    dials = Instruments(rig)
    sun = rig.lights[0][0]
    sun.set_dynamic_shadow_distance_movable_light(520.)
    sun.set_dynamic_shadow_cascades(4)
    sun.set_shadow_bias(.56)
    sun.set_shadow_slope_bias(.8)
    sun.set_editor_property('contact_shadow_length_in_ws',True)
    sun.set_editor_property('contact_shadow_length',1.1)
    sun.get_owner().set_actor_rotation(ue.MathLibrary.find_look_at_rotation(ue.Vector(*SUN),ue.Vector()),False)
    rig.lights[:] = [(c,p) for (c,_),p in zip(rig.lights,[3.85,.79,.31])]
    post = rig.lens.get_editor_property('post_process_settings')
    assert post.get_editor_property('auto_exposure_method')==ue.AutoExposureMethod.AEM_MANUAL
    assert not post.get_editor_property('auto_exposure_apply_physical_camera_exposure')
    rig.data.update(run=os.environ['OCS_HERO_PASS'],states={},sun=SUN,exposure={
        k:post.get_editor_property(k) for k in ['auto_exposure_bias','film_toe']})
    rig.data['materials']=dict(glass=len(materials.glass),lamps=len(materials.lamps),
                               lightplates=len(materials.panels),scroll=len(materials.wheels))

    def shot(label,seat,pose='scan'):
        key = f'{label}_{pose}{seat}'
        offset,pitch,fov,yaw,size = {
            'scan':((0,0,85*seat),-16 if seat else -14,74 if seat else 76,0,(1920,1080)),
            'eye':((0,0,0),-14,76,0,(1920,1080)),
            'panel':((0,210,-80),-16,68,0,(2304,1296)),
            'sight':((0,160,-28),-8,42,0,(1440,1080)),
            'bank':((0,0,0),-54,69,52,(1600,1080)),
            'left':((0,0,0),-54,69,-52,(1600,1080)),
            'lean':((22,55,15),-12,74,0,(1920,1080)),
            'hydraulic':((154,246,-264),-25,37,4,(1440,960)),
            'low':((-135,242,-378),21,44,0,(1600,1080)),
            'across':((-6,242,-378),21,44,-15,(1600,1080)),
            'grazing':((170,155,30),-18,49,-26,(1728,1152))
        }[pose]
        rig.view(key,seat,offset,pitch,fov,size,yaw)
        row = rig.data['frames'][key]
        row.update(state=state['name'],shadows=label!='flat',reflection=label!='matte',
                   mirrors=sorted(mirrors.update(rig.lens)))
        row['flood_fraction'] = 0. if label=='noflood' else state['controls']['lighting_flood_knob']
        for _ in rig.snap(key):
            pass

    for tag in ('cold','day','unlit','dim','night'):
        state = condition(tag)
        rig.light(state['ambient'])
        dusk = state['ambient']<.25
        sun.set_light_color(ue.LinearColor(*((.49,.64,1.) if dusk else (1.,.96,.89)),1.))
        if dusk:
            sun.set_intensity(.128)
            rig.lights[1][0].set_intensity(.128)
        for lamp,cd in floods:
            lamp.set_intensity(cd*state['controls']['lighting_flood_knob'])
        materials.set(state)
        state['motion'] = dials.apply(state,materials.wheels)
        state['light_intensities'] = [c.get_editor_property('intensity') for c,_ in rig.lights]
        rig.data['states'][tag]=state
        materials.views.capture(mirrors)
        for seat in (0,1):
            shot(tag,seat)
            if tag!='unlit':
                shot(tag,seat,'panel')
            if tag!='cold':
                shot(tag,seat,'bank')
            if tag in ('day','night'):
                shot(tag,seat,'lean')
                shot(tag,seat,'left')
                if tag=='day':
                    shot(tag,seat,'grazing')
                    shot(tag,seat,'low')
                    shot(tag,seat,'across')
                if seat:
                    shot(tag,seat,'eye')
            if not seat and tag in ('day','night','cold'):
                shot(tag,seat,'sight')
        if tag=='day':
            sun.set_cast_shadows(False)
            sun.set_editor_property('contact_shadow_length',0.)
            materials.views.capture(mirrors)
            for seat in (0,1):
                shot('flat',seat)
            sun.set_cast_shadows(True)
            sun.set_editor_property('contact_shadow_length',1.1)
            materials.set(state,reflect=False)
            for seat in (0,1):
                shot('matte',seat)
                shot('matte',seat,'grazing')
                shot('matte',seat,'low')
        if tag=='night':
            for lamp,_ in floods:
                lamp.set_intensity(0.)
            materials.views.capture(mirrors)
            for seat in (0,1):
                shot('noflood',seat,'bank')
            for bank in ('engine','flight'):
                state=condition('night')
                state['name']=bank
                state['controls']['armt_light_knob']=state['controls']['compass_light_sw']=0.
                state['levels']={k:float(k==bank) for k in state['levels']}
                for key in state['controls']:
                    if 'lighting_' in key:
                        state['controls'][key]=float(key.endswith('eng_instr_knob' if bank=='engine' else 'flt_instr_knob'))
                materials.set(state)
                state['motion']=dials.apply(state,materials.wheels)
                rig.data['states'][bank]=state
                materials.views.capture(mirrors)
                shot(bank,1,'hydraulic')
    materials.views.release()
    mirrors.release()
    ue.RenderingLibrary.release_render_target2d(rig.target)
    (OUT/'run.json').write_text(json.dumps(rig.data,indent=2))


if __name__=='__main__':
    if os.environ.get('OCS_HERO_PASS'):
        capture()
    else:
        launch()
