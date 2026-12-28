# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 2, matched reimport of the pass 1 source (--before) or the current export."""
from hashlib import sha256
import json
from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'/'pass2'
HARNESS = HERE.parent/'ue5_harness'
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HARNESS),str(HERE.parents[1]/'tools/proto')]
import pass1

BEFORE = '--before' in sys.argv or os.environ.get('OCS_PRIOR')=='1'
GLB = pass1.GLB if BEFORE else HERE/'f5f_2seat.glb'
EXPECTED = pass1.EXPECTED if BEFORE else sha256(GLB.read_bytes()).hexdigest()
PREFIX = 'before_' if BEFORE else ''


def launch():
    from ue5_env import resolve_ue5_root
    OUT.mkdir(parents=True,exist_ok=True)
    assert sha256(GLB.read_bytes()).hexdigest()==EXPECTED
    (OUT/'mounts.json').write_text(json.dumps(pass1.get_mounts()))
    args = [resolve_ue5_root()['editor_cmd'],str(HARNESS/'OCSParity.uproject'),
            '-ExecutePythonScript='+str(Path(__file__).resolve()),'-RenderOffscreen','-unattended',
            '-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog','-stdout',
            '-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics']
    key = os.urandom(8).hex()
    with (OUT/'ue.log').open('wb') as log:
        subprocess.run(args,env=dict(os.environ,OCS_INSPECT=str(OUT),OCS_HERO_PASS=key,OCS_PRIOR=str(int(BEFORE))),
                       stdout=log,stderr=subprocess.STDOUT,timeout=1200,check=True)
    data = json.loads((OUT/(PREFIX+'run.json')).read_bytes())
    report = json.loads((OUT/'editor.json').read_bytes())
    assert data['run']==key and report['sha256']==EXPECTED==sha256(GLB.read_bytes()).hexdigest()
    assert not report['errors'] and not report['interchange_sides']['mismatches']
    assert b'Failed to compile Material' not in (OUT/'ue.log').read_bytes()
    (OUT/(PREFIX+'import.json')).write_bytes((OUT/'editor.json').read_bytes())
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

    # Simplified occlusion envelope at the design eye. RFU mm, full diameters.
    # Back of helmet at -142 mm ahead of the headrest. Never part of the export.
    from ue_materials import Graph
    envelope = [
        ('shell',(0,-45,11),(218,194,230)),
        ('trim',(0,8,23),(213,126,145)),
        ('trim',(0,-35,-102),(151,144,168)),
        ('suit',(0,-29,-368),(377,241,497))]
    for side in (-1,1):
        envelope += [('trim',(101*side,-44,-15),(40,122,139)),
                     ('suit',(137*side,-37,-214),(194,177,177)),
                     ('suit',(194*side,-2,-337),(128,147,302))]
    rig.data['front_envelope_rfu_mm']=envelope
    palette={}
    for name,rgb in dict(shell=(.32,.347,.321),trim=(.018,.021,.023),suit=(.069,.084,.043)).items():
        g=Graph(two_sided=False)
        g.assign(g.param('Paint',rgb),'BASE_COLOR')
        g.assign(g.param('Sheen',.42 if name=='shell' else .78),'ROUGHNESS')
        palette[name]=g.compile()
    body=[]
    for name,origin,diameter in envelope:
        a=rig.actors.spawn_actor_from_object(ue.load_asset('/Engine/BasicShapes/Sphere'),
                                             scene.cm(origin),transient=True)
        c=a.get_component_by_class(ue.StaticMeshComponent)
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        c.set_material(0,palette[name])
        x,y,z=diameter
        a.set_actor_scale3d(ue.Vector(y/1000.,x/1000.,z/1000.))
        body.append(c)
    ue.AutomationLibrary.finish_loading_before_screenshot()

    def shot(seat,pose):
        key = f'{PREFIX}{tag}_{pose}{seat}'
        offset,pitch,fov,yaw,size = {
            'scan':((0,0,85*seat),-16 if seat else -14,74 if seat else 76,0,(1920,1080)),
            'trial':((0,0,70 if seat else 18),-16 if seat else -14,74 if seat else 76,0,(1920,1080)),
            'eye':((0,0,0),-14,76,0,(1920,1080)),
            'radio':((0,0,50),-16,74,0,(1920,1080)),
            'plate':((0,0,50),-16,28,0,(1500,720)),
            'side':((169,60,70),-10,55,-9,(1600,960)),
            'standby':((-106 if seat else -163,282,-257),-14,24,0,(1664,960)),
            'sight':((0,160,-28),-8,42,0,(1440,1080)),
            'camera':((124,210,-25),-7,32,-18,(1600,1040)),
            'edge':((-86,112,32),-6,33,9,(1440,1080)),
            'flight':((-121,275,-163),-11,45,-6,(1728,1296)),
            'lower':((-125 if seat else -185,272,-241),-16,40,0,(1536,1024)),
            'engine':((196,272,-167),-5,33,11,(1440,1080)),
            'brow':((0,0,70),-16,28,0,(1500,720)),
            'high':((0,0,85),-16,28,0,(1500,720)),
            'zoom':((0,0,18),-3,25,0,(1440,960)),
            'center':((0,0,0),-3,25,0,(1440,960)),
            'lean':((22,55,15),-12,74,0,(1920,1080)),
            'low':((-135,242,-378),21,44,0,(1600,1080)),
        }[pose]
        rig.view(key,seat,offset,pitch,fov,size,yaw)
        row = rig.data['frames'][key]
        row.update(state=tag,occupied=all(c.is_visible() for c in body),hood=rig.models['E3_RubberHood'].is_visible(),
                   mirrors=sorted(mirrors.update(rig.lens)))
        assert row['occupied']==bool(seat) and not row['hood']
        for _ in rig.snap(key):
            pass

    for tag in ('day','turn','night'):
        state = condition('day' if tag=='turn' else tag)
        if tag=='turn':
            # Stationary bench test. Decouple the moving dashed horizon from
            # the trimmed miniature, exercise the other hands and LOAD.
            state['name']=tag
            state['values'].update(bank_deg=21,standby_bank_deg=21,pitch_deg=7,
                                   standby_pitch_deg=7,standby_aircraft_mm=1.25,alpha_units=5.5,
                                   vertical_fpm=1800,egt_left_c=615,egt_right_c=606,
                                   rpm_left_pct=94.7,rpm_right_pct=95.9,airspeed_kt=298,mach=.52)
        c,e,_=dials.controls['sight_camera_load_lock']
        if tag=='day':
            home=c.relative_location.copy()
        target=home.copy()
        travel=e['ocs_travel_mm'] if tag=='turn' else 0.
        target.z+=travel*.1
        c.set_relative_location(target,False,True)
        state['latch_mm']=round((c.relative_location.z-home.z)*10,4)
        assert abs(state['latch_mm']-travel)<.001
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
        for seat in (0,1):
            for c in body:
                c.set_visibility(bool(seat))
            materials.views.capture(mirrors)
            if tag=='turn':
                for pose in ('flight','engine','standby','lower'):
                    shot(seat,pose)
                if not seat:
                    shot(0,'camera')
                continue
            for pose in ('scan','trial','flight','engine','lower'):
                shot(seat,pose)
            if seat:
                for pose in ('high','brow','eye','low','radio','plate','side'):
                    shot(1,pose)
            else:
                for pose in ('sight','camera','edge','center','zoom','lean'):
                    shot(0,pose)
    materials.views.release()
    mirrors.release()
    ue.RenderingLibrary.release_render_target2d(rig.target)
    (OUT/(PREFIX+'run.json')).write_text(json.dumps(rig.data,indent=2))


if __name__=='__main__':
    if os.environ.get('OCS_HERO_PASS'):
        capture()
    else:
        launch()
