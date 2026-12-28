# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 4. Calibrated view, material and lighting sequence from pass3.capture.
Standalone editor launches, same offscreen P-UE1 SceneCapture path with CSV stats.
"""
import os,sys,json,math,traceback,subprocess,shutil,time
from pathlib import Path
from hashlib import sha256
sys.dont_write_bytecode=True
SCRIPT=Path(__file__).resolve()
ROOT=SCRIPT.parents[1]
sys.path.insert(0,str(ROOT))
if not os.getenv('OCS_HERO_PASS'):
    sys.argv+=['--study','--sample']
import pass3 as view
from pass3 import OUT, HARNESS, witness, coverage_views, SEAMS, COVERS, JOINS, PROOF, SURVEY
archive=ROOT/'_renders/preserve/GPU-Baseline-250k'
spec=json.loads((archive/'benchmark.json').read_bytes())
models={'A':(archive/'forge.glb',spec['baseline']),'B':(OUT/'fillet.glb','078ffdf0a2c56b41ae3850d2a162f2452d7723142fdaa0b844520c77245953a0')}
variant=os.getenv('OCS_HEEL_GUARD')
repeat=variant in ('1','u','clean','controls')
rerun='evidence/p4controls' if variant=='controls' else 'evidence/p4satin' if variant=='clean' else 'evidence/p4fix' if variant=='u' else 'evidence/p4uv'
if repeat:
    delta=json.loads((ROOT/rerun/'change.json').read_bytes())
    assert delta['source_sha256']==models['B'][1]
    models['B']=(ROOT/'f5f_2seat.glb' if variant=='controls' else OUT/('clean.glb' if variant=='clean' else 'heelwidth.glb' if variant=='u' else 'heelguard.glb'),delta['candidate_sha256'])
def sha(p):return sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_bytes((json.dumps(x,indent=2)+'\n').encode())
def select(key):
    global GLB, EXPECTED, dest, PREFIX, index, letter
    index,letter=int(key[:2]),key[2]
    GLB,EXPECTED=models[letter]
    assert sha(GLB)==EXPECTED
    assert json.loads((ROOT/'pass3_approval.json').read_bytes())['candidate_sha256']==(delta['source_sha256'] if repeat else models['B'][1])
    dest=ROOT/(rerun if repeat else 'evidence/p4')/'gpu'/key
    dest.mkdir(parents=True,exist_ok=True)
    PREFIX='bench4_'
    view.GLB,view.EXPECTED,view.PREFIX,view.__file__=GLB,EXPECTED,PREFIX,str(SCRIPT)
    os.environ['OCS_RUN4']=key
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
    if COVERS:
        stroke_homes=operating.home(rig)
        if not STUDY:
            assert PREFIX=='covers4_' and EXPECTED==coverage_views.R4
            # Like the R4 datum, keep the matched comparator only once.
            covers.A.mkdir(parents=True,exist_ok=True)
            rig.out=covers.A
    for name,c in rig.models.items():
        c.set_visibility(name!='E3_RubberHood')
    rig.plane.set_actor_location(ue.Vector(0,0,-6000),False,True)
    rig.asphalt = runway(rig)
    parts = list(slots(scene.doc,rig.cockpit))
    mirrors = rig.Mirrors(scene,rig.cockpit)
    materials = Surfaces(rig,parts)
    # New diffusing inserts use only the console bank. This is a
    # transient editor mapping of the designated F2 finish cell.
    import surfaces
    pointer=None
    indices=[]
    for node,c,i,m in parts:
        cid=node.get('extras',{}).get('ocs_control_id','')
        if not (cid.removeprefix('rear_').startswith('lighting_') and
                cid.endswith('_knob') and m['name']=='F2_Finishes'):
            continue
        if pointer is None:
            from ue_materials import Graph,SAMPLER
            maps=surfaces.textures(c,i)
            g=Graph(two_sided=False)
            g.inputs['UV']=g.node('TextureCoordinate')
            g.tex('Paint',maps['BaseColorTexture'],SAMPLER.SAMPLERTYPE_COLOR,False)
            g.tex('Orm',maps['MetallicRoughnessTexture'],SAMPLER.SAMPLERTYPE_LINEAR_COLOR,False)
            g.tex('Detail',maps['NormalTexture'],SAMPLER.SAMPLERTYPE_NORMAL,False)
            g.param('Gain',0.)
            g.assign(g.inputs['Paint'],'BASE_COLOR')
            g.assign(g.inputs['Detail'],'NORMAL')
            for prop,channel in [('AMBIENT_OCCLUSION','R'),('ROUGHNESS','G'),('METALLIC','B')]:
                g.assign(g.inputs['Orm'],prop,channel)
            g.assign(g.custom('return (abs(UV.y*2048.-883.)<12.)?Paint*float3(1.,.842,.637)*Gain*.64:float3(0.,0.,0.);',
                              'UV Paint Gain'),'EMISSIVE_COLOR')
            pointer=g.compile()
        indices.append(c.create_dynamic_material_instance(i,pointer))
    rig.data['index_lights']=len(indices)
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

    rig.out=dest
    plans={'day':'eye'}
    if SEAMS:
        strokes={n:(rig.cockpit[n].relative_location.copy(),rig.cockpit[n].get_world_location())
                 for prefix in ('','Rear_') for n in (prefix+'gear_downlock_override',prefix+'ArrestingHook_Plunger',prefix+'rudder_pedal_adjust')}
        for suffix in ('','_001'):
            for side in 'lr':
                name='engine_start_'+side+'_btn'+suffix
                button=rig.cockpit[name]
                strokes[name]=(button.relative_location.copy(),button.get_world_location())
    for tag,poses in plans.items():
        state=condition(tag if tag in ('night','cold','dim') else 'day')
        if JOINS:
            coverage_views.hook_motion(rig,state,tag,homes)
        if JOINS and tag in ('darkPlate','darkGlass'):
            state=condition('night')
            if tag=='darkPlate':
                state['levels']['console']=0.
            else:
                state['reflect']=False
        if tag=='allLamps':
            state['lamps']=sorted(materials.lamps)
        if SURVEY:
            coverage_views.configure(rig,materials,state,tag)
        state['name']=tag
        state['values']['intake_doors']={'stripe':1,'open':2}.get(tag,0)
        state['source']=(-.21,.80,.56) if tag=='rake' else SUN
        if PROOF:
            state['source']=(-.63,-.75,.21)
            if tag=='clay':
                neutral=Graph(two_sided=False)
                neutral.assign(neutral.param('Coat',(.23,.23,.23)),'BASE_COLOR')
                neutral.assign(neutral.param('Rough',.53),'ROUGHNESS')
                material=neutral.compile()
                state['clay_slots']=0
                for node,c,i,m in parts:
                    if (m.get('alphaMode','OPAQUE')=='OPAQUE' and not m.get('doubleSided',False)
                            and m['name'] not in ('OCS_HUD','OCS_RADAR_SCOPE','OCS_RADAR_REPEATER','Silvered mirror')):
                        c.set_material(i,material)
                        state['clay_slots']+=1
                ue.AutomationLibrary.finish_loading_before_screenshot()
        sun.get_owner().set_actor_rotation(ue.MathLibrary.find_look_at_rotation(
            ue.Vector(*state['source']),ue.Vector()),False)
        rig.light(state['ambient'])
        dusk = state['ambient']<.25
        sun.set_light_color(ue.LinearColor(*((.49,.64,1.) if dusk else (1.,.96,.89)),1.))
        if dusk:
            sun.set_intensity(.128)
            rig.lights[1][0].set_intensity(.128)
        # Separate maintenance-light inspection. Never use this fill on flight views.
        if tag in ('bench','test','mid','raised','closed','pressed'):
            fill=rig.lights[2][0]
            state['fill']=(.74,-.42,.56)
            fill.get_owner().set_actor_rotation(ue.MathLibrary.find_look_at_rotation(
                ue.Vector(*state['fill']),ue.Vector()),False)
            fill.set_light_color(ue.LinearColor(1.,.986,.95,1.))
            fill.set_intensity(4.15)
            rig.lights[1][0].set_intensity(2.65)
        if PROOF:
            rig.lights[1][0].set_intensity(1.65)
        if COVERS:
            covers.test_iff(state,tag)
        if SEAMS:
            witness.diagnostic(ue,rig,state,tag,strokes)
            if COVERS:
                covers.aim(ue,rig,state,tag)
        for lamp,cd in floods:
            lamp.set_intensity(cd*state['controls']['lighting_flood_knob'])
        for mid in indices:
            mid.set_scalar_parameter_value('Gain',state['levels']['console'])
        materials.set(state,reflect=state.get('reflect',True))
        state['motion'] = dials.apply(state,materials.wheels)
        if COVERS:
            operating.apply(ue,rig,state,tag,stroke_homes)
        if SEAMS:
            witness.installed(rig,state)
        state['light_intensities'] = [c.get_editor_property('intensity') for c,_ in rig.lights]
        rig.data['states'][tag]=state
        rendered=json.loads(json.dumps(state))
        assert rendered==spec['day_state'],[k for k in rendered if rendered[k]!=spec['day_state'].get(k)]
        rig.command("csv.CompressionMode 0")
        rig.command("CsvCategory RHI enable")
        rig.command("CsvCategory DrawCall enable")
        # Counterbalanced seats and live/fixed order within each pair of launches.
        reverse=(index//2)%2
        run_id=rig.data['run']
        rig.data['series']=[]
        for seat in ([1,0] if reverse else [0,1]):
            key=f'dual_day_eye{seat}'
            for c in body:c.set_visibility(bool(seat))
            materials.views.capture(mirrors)
            rig.models['E3_RubberHood'].set_visibility(False)
            rig.view(key,seat,(0,0,0),-16 if seat else -14,74 if seat else 76,(1920,1080),0)
            row=rig.data['frames'][key]
            active=sorted(mirrors.update(rig.lens))
            row.update(state=tag,occupied=all(c.is_visible() for c in body),hood=rig.models['E3_RubberHood'].is_visible(),mirrors=active)
            assert json.loads(json.dumps(row))==spec['frozen_views'][key],row
            yield from rig.snap(key)
            for i in range(96):
                assert sorted(mirrors.update(rig.lens))==active
                rig.lens.capture_scene()
                yield
            for j,variant in enumerate((['fixed','live','live','fixed'] if reverse else ['live','fixed','fixed','live'])):
                label=f"p4_{run_id}_s{seat}_{variant}_{j}"
                start=0
                for i in range(48+128+18):
                    if i==48:
                        start=time.time()
                        rig.command(f"CsvProfile STARTFILE={label}")
                        rig.command("CsvProfile START")
                    if i==176:
                        rig.command("CsvProfile STOP")
                        rig.data['series'].append(dict(seat=seat,mode=variant,label=label,start=start,end=time.time()))
                    if variant=='live':
                        assert sorted(mirrors.update(rig.lens))==active
                    rig.lens.capture_scene()
                    yield
                ue.log('Pass4 sample '+label)
    materials.views.release()
    mirrors.release()
    ue.RenderingLibrary.release_render_target2d(rig.target)
    rig.data.update(model=EXPECTED,variant=letter,source=str(GLB.relative_to(ROOT)),key=os.environ['OCS_RUN4'])
    save(OUT/(PREFIX+'run.json'),rig.data)

def editor():
    import unreal as ue
    select(os.environ['OCS_RUN4'])
    script=getattr(ue,'EditorPythonScripting',None) or ue.EditorPythonScriptingLibrary
    script.set_keep_python_script_alive(True)
    generator=capture()
    def tick(_dt):
        try:
            next(generator)
            return
        except StopIteration:pass
        except Exception:ue.log_error(traceback.format_exc())
        ue.unregister_slate_post_tick_callback(handle)
        script.set_keep_python_script_alive(False)
    handle=ue.register_slate_post_tick_callback(tick)

def launch(key):
    select(key)
    if (dest/'record.json').exists():raise RuntimeError('Frozen run already exists')
    fields="timestamp,name,driver_version,pstate,clocks.current.graphics,clocks.current.memory,temperature.gpu,power.draw,utilization.gpu,memory.used"
    with (dest/'telemetry.csv').open('wb') as stream:
        proc=subprocess.Popen(['nvidia-smi','--query-gpu='+fields,'--format=csv,nounits','-lms','250'],stdout=stream,creationflags=subprocess.CREATE_NO_WINDOW)
        try:view.launch()
        finally:
            proc.terminate()
            proc.wait()
    rec=json.loads((OUT/(PREFIX+'run.json')).read_bytes())
    assert len(rec['series'])==8 and rec['model']==EXPECTED
    logs=(OUT/'ue.log').read_text(errors='replace').splitlines()
    (dest/'engine.txt').write_text('\n'.join(l for l in logs if any(w in l for w in ('CsvProfiler','D3D12 Adapter','RHI Selected','RHI Name','RHI Selected','Feature Level','Driver Version','LogCsvProfiler','GPU Device','MeshDrawCommands','GPU Frame','RHI: Using','Pass4 sample','Interchange start importing','nearly zero','ScreenPercentage','DynamicRes.OperationMode','r.VSync','t.MaxFPS'))),encoding='utf-8')
    shutil.copyfile(OUT/(PREFIX+'import.json'),dest/'import.json')
    import csv
    for s in rec['series']:
        csvfile,=(HARNESS/'Saved/Profiling').rglob(s['label']+'.csv')
        rows=list(csv.reader(csvfile.read_text(encoding='utf-8-sig',errors='replace').splitlines()))
        i=max(i for i,r in enumerate(rows) if 'RHI/DrawCalls' in r)
        names=['GPUTime','FrameTime','RHI/DrawCalls','RHI/PrimitivesDrawn']
        assert 127<=i<=131, (i,csvfile)
        s['file_sha256']=sha(csvfile)
        s['rows']={k:[float(r[rows[i].index(k)]) for r in rows[1:i]] for k in names}
        import statistics
        print(s['label'],i-1,*[statistics.median(v[16:-16]) for v in s['rows'].values()],flush=True)
        assert min(s['rows']['GPUTime'][16:-16])>0
    rec['hashes']={p.name:sha(p) for p in dest.iterdir() if p.is_file() and p.name!='record.json'}
    save(dest/'record.json',rec)
if __name__=='__main__':
    if os.getenv('OCS_HERO_PASS'):editor()
    else:
        for key in sys.argv[1:]:
            if not key.startswith('--'):launch(key)
