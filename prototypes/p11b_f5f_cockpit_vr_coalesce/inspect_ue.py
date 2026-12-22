# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Stock Interchange and P-UE1 cameras. Run with python -B from the repository root."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent/'ue5_harness'
GLB = HERE/'f5f_2seat.glb'


def launch():
    sys.path.insert(0, str(HERE.parents[1]/'tools/proto'))
    from ue5_env import resolve_ue5_root
    out = HERE/'_renders'/('inspection_'+uuid.uuid4().hex[:9])
    out.mkdir(parents=True)
    print(out, flush=True)
    digest = hashlib.sha256(GLB.read_bytes()).hexdigest()
    args = [resolve_ue5_root()['editor_cmd'], str(HARNESS/'OCSParity.uproject'),
            '-ExecutePythonScript='+str(Path(__file__).resolve()), '-RenderOffscreen', '-unattended',
            '-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog','-stdout',
            '-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics']
    with (out/'editor.log').open('wb') as log:
        subprocess.run(args, env=dict(os.environ, OCS_INSPECT=str(out), OCS_P11B='1'),
                       stdout=log, stderr=subprocess.STDOUT, timeout=1200, check=True)
    report = json.loads((out/'editor.json').read_bytes())
    assert digest == report['sha256'] == hashlib.sha256(GLB.read_bytes()).hexdigest()
    assert not report['errors'] and not report['interchange_sides']['mismatches']
    assert b'Failed to compile Material' not in (out/'editor.log').read_bytes()
    results = json.loads((out/'run.json').read_bytes())
    print('Verified',len(report['bindings']),'controls and',len(results['frames']),'captures')


def capture():
    sys.path.insert(0, str(HARNESS))
    import inspection_editor as rig
    from inspection_displays import Samples, MODE, sight, tube
    from ue_materials import Graph, SAMPLER, slots
    import unreal as ue

    scene = rig.scene
    scene.source = GLB
    scene.raw = GLB.read_bytes()
    scene.doc = json.loads(scene.raw[20:20+int.from_bytes(scene.raw[12:16],'little')])
    rig.initialize(cockpit_only=True)
    for c in rig.models.values():
        c.set_visibility(True)
    rig.lights[0][0].set_cast_shadows(False)
    rig.plane.set_actor_location(ue.Vector(0,0,-6000), False, True)
    rig.light(1.)

    def photo(key, seat, *args, mirrors=None, **kwargs):
        rig.view(key, seat, *args, **kwargs)
        if mirrors:
            rig.data['frames'][key]['mirrors'] = sorted(mirrors.update(rig.lens))
        for _ in rig.snap(key):
            pass

    for seat in (0,1):
        photo(f'static{seat}',seat)
    components = rig.cockpit
    channels = scene.doc['extras']['lens_channels']
    emitters = {}
    graph = None
    original_slots = list(slots(scene.doc,components))
    mirrors = rig.Mirrors(scene,components)
    for node,component,i,mat in original_slots:
        if mat['name'] != 'F2_Annunciators':
            continue
        cid = node.get('extras',{}).get('ocs_atlas_id')
        if not cid:
            continue  # non-emitting support
        assert cid not in emitters and channels[cid]['node']==node['name']
        if graph is None:
            tex = {str(p.parameter_info.name):p.parameter_value for p in
                   component.get_material(i).get_editor_property('texture_parameter_values')}
            ue.log('P11B atlas maps '+str(list(tex)))
            g = Graph(two_sided=False)
            g.tex('Surface',tex['BaseColorTexture'],SAMPLER.SAMPLERTYPE_COLOR,False)
            g.tex('Energy',tex['EmissiveTexture'],SAMPLER.SAMPLERTYPE_COLOR,False)
            g.tex('Response',tex['MetallicRoughnessTexture'],SAMPLER.SAMPLERTYPE_LINEAR_COLOR,False)
            g.tex('Detail',tex['NormalTexture'],SAMPLER.SAMPLERTYPE_NORMAL,False)
            g.param('Level',0.)
            g.assign(g.inputs['Surface'],'BASE_COLOR')
            g.assign(g.inputs['Detail'],'NORMAL')
            for prop,channel in [('AMBIENT_OCCLUSION','R'),('ROUGHNESS','G'),('METALLIC','B')]:
                g.assign(g.inputs['Response'],prop,channel)
            g.assign(g.custom('return Energy*Level;', 'Energy Level'),'EMISSIVE_COLOR')
            graph = g.compile()
        emitters[cid] = component.create_dynamic_material_instance(i,graph)
    assert channels.keys() == emitters.keys()
    class DisplayTest(Samples):
        def __init__(self):
            self.nodes = {n['name']:n for n in scene.doc['nodes']}
            self.components = components
            self.glass = components['OpticalSight_CombinerGlass'].create_dynamic_material_instance(0, sight())
            screen = tube()
            self.scopes = [components[k+'Dial_APQ159'].create_dynamic_material_instance(0,screen)
                           for k in ('','Rear_')]
            self.emitters = {}  # light the actual new atlas below

    screens = DisplayTest()
    ue.AutomationLibrary.finish_loading_before_screenshot()
    states = rig.data['states'] = {}
    settings = [('day',0,'MSL',0), ('night',0,'GUNS',0), ('A',1,'MSL',1), ('B',1,'GUNS',1),
                ('dark',1,'',None), ('DM',1,'DF MSL',1), ('DG',1,'DF GUNS',0), ('manual',1,'MAN',1)]
    for state,seat,mode,authority in settings:
        dim = state in ('night','B')
        rig.light(.095 if dim else 1.)
        sample = {'DM':'A','DG':'B'}.get(state,state)
        record = states[state] = screens.apply(sample)
        level = 0. if state=='dark' else (.35 if dim else 1.65)
        record.update(power=level, mode=mode, authority=authority)
        for cid,mid in emitters.items():
            key = cid.removeprefix('rear_')
            on = key in (f"radar_scale_{record['scale']}_lamp",'master_caution_btn','aoa_onspeed_lamp')
            if key.startswith('fire_'):
                on = ('_r_' if state in ('A','B') else '_l_') in key
            if key=='fcr_lamp':
                on = int(cid.startswith('rear_')) == authority
            if cid in MODE:
                on = MODE[cid] in mode.split()
            mid.set_scalar_parameter_value('Level',level if on else 0.)
            if level and on:
                record['emitting'][cid] = level
        if state in ('day','night','A','B'):
            pose = [(0,0,85),-16.,74.] if seat else []
            for size in rig.sizes:
                photo(state+'_'+str(size[0]),seat,*pose,size=size,mirrors=mirrors)
            if state=='day':
                photo('ue5',0,size=(768,432),mirrors=mirrors)
            if state in ('day','A'):
                photo(f'lean{seat}',seat,(80,45,30) if seat else (28,55,-20),-14.,80.,mirrors=mirrors)
                photo(f'close{seat}',seat,(85,260,-70) if seat else (0,260,-95),-24,59.,mirrors=mirrors)
        else:
            photo(state,1,(115,260,-70),-20.,42.,size=(1200,800),mirrors=mirrors)
    # Keep both stations present, including in reflections. Sample the same
    # design eyes and console poses, separately charging mirror updates.
    def profile():
        screens.apply('day')
        for cid,mid in emitters.items():
            mid.set_scalar_parameter_value('Level', states['day']['emitting'].get(cid,0.))
        rig.token = rig.out.name
        yield from rig.profile(mirrors, variants=('base','fixed','live'))
        mirrors.release()
        ue.RenderingLibrary.release_render_target2d(rig.target)
        (rig.out/'run.json').write_text(json.dumps(rig.data,indent=2))
    rig.script = getattr(ue,'EditorPythonScripting',None) or ue.EditorPythonScriptingLibrary
    rig.script.set_keep_python_script_alive(True)
    rig.iterator = profile()
    rig.handle = ue.register_slate_post_tick_callback(rig.tick)


if __name__ == '__main__':
    if os.environ.get('OCS_P11B'):
        capture()
    else:
        launch()
