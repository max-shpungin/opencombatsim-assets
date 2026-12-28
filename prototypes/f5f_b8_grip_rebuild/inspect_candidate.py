# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Clean offscreen Interchange inspection. Run from repository root with Python."""
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent/'ue5_harness'
BATCH = HERE.parent/'p11b_f5f_cockpit_vr_coalesce'
GLB = HERE/'f5f_2seat.glb'
sys.path[:0] = [str(HERE),str(HARNESS),str(BATCH),str(HERE.parent/'f5f_cockpit_polish')]


def launch(mode):
    sys.path.insert(0,str(HERE.parents[1]/'tools/proto'))
    from ue5_env import resolve_ue5_root
    out = HERE/'_renders'/('lamps' if mode=='lamps' else 'ue')
    if mode == 'packet':
        out = out/'packet'
    out.mkdir(parents=True,exist_ok=True)
    args = [resolve_ue5_root()['editor_cmd'], str(HARNESS/'OCSParity.uproject'),
            '-ExecutePythonScript='+str(Path(__file__).resolve()), '-RenderOffscreen','-unattended',
            '-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog','-stdout',
            '-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics']
    digest = sha256(GLB.read_bytes()).hexdigest()
    with (out/(mode+'.log')).open('wb') as log:
        subprocess.run(args, env=dict(os.environ,OCS_INSPECT=str(out),OCS_POLISH=mode,OCS_P11B=mode),
                       stdout=log,stderr=subprocess.STDOUT,timeout=1200,check=True)
    report = json.loads((out/'editor.json').read_bytes())
    assert digest==report['sha256']==sha256(GLB.read_bytes()).hexdigest()
    assert not report['errors'] and not report['interchange_sides']['mismatches']
    assert b'Failed to compile Material' not in (out/(mode+'.log')).read_bytes()
    if mode not in ('monitor','lamps'):
        (out/'editor.json').replace(out/(mode+'_editor.json'))
    result = json.loads((out/('run.json' if mode in ('monitor','lamps') else mode+'.json')).read_bytes())
    print(mode, digest, len(report['bindings']), len(result['frames']))


def capture(mode):
    import inspect_ue as batch
    if mode in ('lamps','monitor'):
        import inspection_editor  # installs the P-11 shader module path
        import inspection_displays
        inspection_displays.STATES.update(day=(1,10,332,72),night=(1,20,224,86),
                                          A=(1,10,386,78),B=(1,5,308,62))
        if mode == 'monitor':
            # Native UE thumbnail for the embedded comparison only. All B06
            # measurements use the original 1080p and 1440p render targets.
            original_view = inspection_editor.view

            def view(key, *args, **kwargs):
                if key == 'ue5':
                    kwargs['size'] = (384, 216)
                original_view(key, *args, **kwargs)

            inspection_editor.view = view
        batch.GLB = GLB
        batch.capture()
        return
    import unreal as ue
    import inspection_editor as rig
    scene = rig.scene
    scene.source = GLB
    scene.raw = GLB.read_bytes()
    scene.doc = json.loads(scene.raw[20:20+int.from_bytes(scene.raw[12:16],'little')])
    rig.initialize(cockpit_only=True)
    for c in rig.models.values():
        c.set_visibility(True)
    rig.lights[0][0].set_cast_shadows(False)
    rig.plane.set_actor_location(ue.Vector(0,0,-6000),False,True)
    rig.light(1.)

    def photo(name,seat,eye,aim,fov,size=(1056,1056)):
        dx,dy,dz = [b-a for a,b in zip(eye,aim)]
        pitch = math.degrees(math.atan2(dz,math.hypot(dx,dy)))
        yaw = math.degrees(math.atan2(dx,dy))
        base = math.degrees(2*math.atan(math.tan(math.radians(fov/2))*size[1]/size[0]*16/9))
        rig.view(name,seat,eye,pitch,base,size,yaw)
        for _ in rig.snap(name):
            pass

    if mode=='packet':
        # Native close-up of the installed pilot grip for the locked packet.
        photo('packet_grip',0,(-202,410,-366),(0,280,-523),52.,(240,240))
    elif mode=='grips':
        rig.data['travel'] = batch.travel(scene,rig.cockpit,ue)
        for seat in (0,1):
            for label,eye in [('control',(-212,330,-464)),('worn',(-115,74,-403)),
                              ('profile',(-202,410,-366)),('pair',(214,387,-446)),
                              ('thumb',(-152,103,-420)),('palm',(148,92,-410))]:
                photo(f'grip{seat}_{label}',seat,eye,(0,280,-523),52.)
            photo(f'steer{seat}',seat,(-170,150,-120),(-25,290,-578),28.)
            photo(f'hand{seat}',seat,(0,0,0),(0,280,-518),36.,(1440,1080))
        # Remove the surrounding cockpit for a silhouette and edge check.
        for name,c in rig.models.items():
            c.set_visibility(name.endswith('_Front') and name.split('_Front')[0] in
                             ('stick_roll','stick_trigger','nosewheel_steering','trim_roll',
                              'pitch_damper_cutoff','weapon_release','radar_search'))
        rig.light(1.4)
        rig.lights[1][0].set_intensity(3.)
        for k,eye in enumerate([(-340,272,-507),(305,400,-457),(-202,66,-448),(310,269,-519)]):
            photo('shape'+str(k),0,eye,(0,281,-522),38.,(1024,1024))
    else:
        if mode=='display':
            from display_checks import inspect
        else:
            from powered import inspect
        inspect(rig,photo)
    ue.RenderingLibrary.release_render_target2d(rig.target)
    (rig.out/(mode+'.json')).write_text(json.dumps(rig.data,indent=2))


if __name__=='__main__':
    if os.environ.get('OCS_POLISH'):
        capture(os.environ['OCS_POLISH'])
    else:
        for mode in sys.argv[1:] or ['grips','powered','display','lamps','monitor','packet']:
            launch(mode)
