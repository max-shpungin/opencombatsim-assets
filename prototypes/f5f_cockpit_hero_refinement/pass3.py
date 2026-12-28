# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 3, matched reimport of the approved pass 2 source (--before) the last revision (--r1), or the current export."""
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

STUDY = '--study' in sys.argv or os.environ.get('OCS_STUDY')=='1'
R2 = '--compare-r2' in sys.argv or os.environ.get('OCS_MATCH_R2')=='1'
STUDY = STUDY or R2
FEET = '--feet' in sys.argv or os.environ.get('OCS_HEELS')=='1'
BEFORE = '--before' in sys.argv or os.environ.get('OCS_PRIOR')=='1'
R1 = '--r1' in sys.argv or os.environ.get('OCS_REFERENCE')=='1'
GLB = OUT/'prior.glb' if BEFORE else HERE/'f5f_2seat.glb'
EXPECTED = '818b7b6363780a81dda22a6e2b5f7458e4b451078f269ffb66aa794da2c01133' if BEFORE else sha256(GLB.read_bytes()).hexdigest()
PREFIX = 'prior_' if BEFORE else 'p3_'

if STUDY:
    assert not (BEFORE or R1 or FEET)
    GLB=OUT/'study.glb'
    if not R2:
        EXPECTED=sha256(GLB.read_bytes()).hexdigest()
    PREFIX='focus_' if os.environ.get('OCS_P3_FOCUS')=='1' else 'study_'
    if R2:
        GLB=OUT/'compare_r2.glb'
        EXPECTED='d969fdb3d3fad578f8f5f09ecda720ec1383d9c984fbbb0cbd5472ddd1f675d8'
        PREFIX='match_'

if R1:
    GLB=OUT/'revision1.glb'
    EXPECTED='104a7d7e61d3e1bf03acac30a6f96dbfcb09f58d691b0881bf45ac44234aecce'
    PREFIX='r1_'


if FEET:
    assert not BEFORE
    PREFIX+='feet_'


OBLIQUE='--oblique' in sys.argv or os.environ.get('OCS_OBLIQUE')=='1'
if OBLIQUE:
    assert not (FEET or R1 or R2 or BEFORE)
    if not STUDY:
        EXPECTED='1aa3fa3d5bdf95f72975f1d4c019b908fd9fd7afd7aa4c3c8644b4f713f69f3c'
    PREFIX='foot4_' if STUDY else 'foot3_'


PROOF='--proof' in sys.argv or os.environ.get('OCS_PROOF')=='1'
JOINS='--joins' in sys.argv or os.environ.get('OCS_JOINS')=='1'
TRIAL='--sample' in sys.argv or os.environ.get('OCS_SEAM_TEST')=='1'
COVERS='--covers' in sys.argv or os.environ.get('OCS_P3_COVERS')=='1'
SEAMS=TRIAL or COVERS or '--seams' in sys.argv or os.environ.get('OCS_SEAMS')=='1'
SURVEY=SEAMS or JOINS or PROOF or '--survey' in sys.argv or os.environ.get('OCS_P3_SURVEY')=='1'
if SURVEY:
    import coverage_views
    assert not (OBLIQUE or R1 or R2 or BEFORE or FEET)
    PREFIX='survey_' if STUDY else 'return_'
    if PROOF:
        PREFIX='proof_' if STUDY else 'control_'
    if JOINS:
        assert not PROOF
        PREFIX='fit5_' if STUDY else 'fit4_'
    if SEAMS:
        import witness
        assert not PROOF and not JOINS
        PREFIX=('sample_' if TRIAL else 'seams_') if STUDY else 'datum_'
        if COVERS:
            assert not TRIAL
            from handoff import covers,operating
            PREFIX='covers_' if STUDY else 'covers4_'
    if not STUDY:
        EXPECTED=coverage_views.R4
        if sha256(GLB.read_bytes()).hexdigest()!=EXPECTED:
            GLB=OUT/'returned.glb'


def launch():
    from ue5_env import resolve_ue5_root
    OUT.mkdir(parents=True,exist_ok=True)
    if SURVEY and not STUDY and GLB.parent==OUT:
        data=subprocess.check_output(['git','show','67b7460:prototypes/'+HERE.name+'/f5f_2seat.glb'],cwd=HERE)
        assert sha256(data).hexdigest()==EXPECTED
        GLB.write_bytes(data)
    if R2:
        data=subprocess.check_output(['git','show','88d4820:prototypes/'+HERE.name+'/f5f_2seat.glb'],cwd=HERE)
        assert sha256(data).hexdigest()==EXPECTED
        GLB.write_bytes(data)
    if R1:
        assert not BEFORE
        data=subprocess.check_output(['git','show','6275bfd:prototypes/'+HERE.name+'/f5f_2seat.glb'],cwd=HERE)
        assert sha256(data).hexdigest()==EXPECTED
        GLB.write_bytes(data)
    if BEFORE:
        import generate
        a=generate.Assembly()
        generate.camera(a)
        generate.blades(a)
        generate.standby(a)
        prior=a.encode()
        assert sha256(prior).hexdigest()==EXPECTED
        GLB.write_bytes(prior)
    assert sha256(GLB.read_bytes()).hexdigest()==EXPECTED
    (OUT/'mounts.json').write_text(json.dumps(pass1.get_mounts()))
    args = [resolve_ue5_root()['editor_cmd'],str(HARNESS/'OCSParity.uproject'),
            '-ExecutePythonScript='+str(Path(__file__).resolve()),'-RenderOffscreen','-unattended',
            '-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog','-stdout',
            '-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics']
    key = os.urandom(8).hex()
    with (OUT/'ue.log').open('wb') as log:
        subprocess.run(args,env=dict(os.environ,OCS_INSPECT=str(OUT),OCS_P3_COVERS=str(int(COVERS)),OCS_SEAMS=str(int(SEAMS)),OCS_SEAM_TEST=str(int(TRIAL)),OCS_JOINS=str(int(JOINS)),OCS_P3_SURVEY=str(int(SURVEY)),OCS_PROOF=str(int(PROOF)),OCS_OBLIQUE=str(int(OBLIQUE)),OCS_HERO_PASS=key,OCS_PRIOR=str(int(BEFORE)),OCS_REFERENCE=str(int(R1)),OCS_HEELS=str(int(FEET)),OCS_STUDY=str(int(STUDY)),OCS_MATCH_R2=str(int(R2))),
                       stdout=log,stderr=subprocess.STDOUT,timeout=1200,check=True)
    data = json.loads((OUT/(PREFIX+'run.json')).read_bytes())
    report = json.loads((OUT/'editor.json').read_bytes())
    assert data['run']==key and report['sha256']==EXPECTED==sha256(GLB.read_bytes()).hexdigest()
    assert not report['errors'] and not report['interchange_sides']['mismatches']
    assert b'Failed to compile Material' not in (OUT/'ue.log').read_bytes()
    (OUT/(PREFIX+'import.json')).write_bytes((OUT/'editor.json').read_bytes())
    if BEFORE or R1 or R2 or (SURVEY and not STUDY and GLB.parent==OUT):
        GLB.unlink()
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

    def shot(seat,pose):
        if FEET and pose not in ('heel','lefttoe'):
            return
        key = f'{PREFIX}{tag}_{pose}{seat}'
        from math import degrees,atan2,hypot
        # Fixed cockpit, separate view policies. Parallel pupils, no toe-in.
        # These editor views use a 64 mm test separation, not a headset.
        glance=pose.startswith(('tempLook','micLook','jetLook'))
        hood=(STUDY or JOINS) and (glance or pose in ('eyeL','eyeR','hood','leanL','leanR','scope'))
        hood=hood or (COVERS and pose=='hoodOnInstalled')
        rig.models['E3_RubberHood'].set_visibility(hood)
        if glance:
            from math import sin,cos
            # Rotate the pupil baseline with the head. Keep both optical
            # axes parallel. One unchanged lean for the two inspections.
            aim={'micLook':(-302,392.3,-383),'tempLook':(142,682,-446.7),
                 'jetLook':(-115.5,682,-497.9)}[pose[:-1]]
            origin=(0,0,0) if pose.startswith('jet') else (105,60,-110)
            x,y,z=[u-v for u,v in zip(aim,origin)]
            az=atan2(x,y)
            sep=32 if pose.endswith('R') else -32
            offset=(origin[0]+sep*cos(az),origin[1]-sep*sin(az),origin[2])
            pitch,yaw=degrees(atan2(z,hypot(x,y))),degrees(az)
            fov,size=43,(1440,1080)
        elif pose in ('eyeL','eyeR','hood','eye','leanL','leanR'):
            offset={'eyeL':(-32,0,0),'eyeR':(32,0,0),'hood':(0,0,0),
                    'eye':(0,0,0),'leanL':(-95,102,-45),'leanR':(95,102,-45)}[pose]
            pitch,fov,yaw,size=(-16 if seat else -14),(74 if seat else 76),0,(1920,1080)
        elif pose=='monitor':
            offset=(0,0,50 if seat else 18)
            pitch,fov,yaw,size=(-16 if seat else -14),(74 if seat else 76),0,(1920,1080)
        else:
            size=(1440,1080)
            offset,aim,fov=(covers.poses(seat) if COVERS else witness.poses(seat,TRIAL,tag) if SEAMS else coverage_views.joins(seat) if JOINS else coverage_views.views(seat) if SURVEY else {
                'actuator':((393,-141,-28),(174,-195,-98),56),
                'joint':((379,23,-138),(174,-179,-109),46),
                'sill':((258,210,-337),(285,485,-790),39),
                'shell':((373,290,25),(144,-99,-213),64),
                'cheek':((257,334,30),(62,615,-135),63),
                'aft':((-137,60,27),(-359,-103,-78),68),
                'scope':((0,0,0),(0,689,-302),52),
                'portedge':((-154,306,-205),(-282,480,-478),51),
                'rocker':((-166,290,-306),(-358,378,-423),53),
                'throttle':((-93,222,-204),(-344,394,-400),44),
                'heel':((-75,249,-382),(-165,517,-846),47),
                'pairDown':((0,-82,-70),(0,796,-696),48),
                'portDown':((-112,25,-146),(-176,807,-745),23),
                'starDown':((116,25,-146),(176,807,-745),23),
                'lefttoe':((-160,411,-613),(-178,782,-756),42),
                'toe':((160,411,-613),(178,782,-756),42),
                'buckle':((-145,349,-402),(-36,80,-729),40),
                'high':((0,0,0),(0,652,-122),42),
                'foot':((75,249,-382),(165,517,-846),47),
                'pedals':((19,194,-413),(35,734,-757),62),
                'cushion':((81,410,-158),(0,99,-603),61),
                'head':((-202,371,30),(0,-110,-41),54),
                'port':((-112,55,-164),(-350,146,-515),62),
                'power':((-87,376,-237),(-317,205,-494),52),
                'radios':((-178,35,-207),(-348,-128,-518),63),
                'starboard':((148,101,-189),(371,83,-561),74),
                'centre':((140,180,-204),(0,641,-425),51),
                'lower':((-102,86,-235),(-155,659,-469),59),
                'flight':((-63,266,-144),(-140,692,-261),51),
                'grip':((203,475,-180),(0,221,-476),63),
                'metal':((285,555,-144),(244,693,-184),14) if seat else
                        ((300,539,-206),(356,693,-248),13),
                'corner':((188,544,-126),(222,694,-160),12) if seat else
                         ((311,556,-153),(342,694,-200),13),
                'type':((51,358,-264),(154,680,-445),12),
                'sleeve':((0,0,50 if seat else 18),(244,693,-184) if seat else (356,693,-248),9),
                'bankeye':((0,0,18),(355,-248,-510),21),
                'boost':((156,354,-294),(275,670,-461),38),
                'aux':((194,380,-135),(263,694,-180),33) if seat else
                      ((259,380,-193),(356,694,-235),34),
                'rim':((333,470,-135),(256,694,-181),42) if seat else
                      ((229,502,-160),(356,694,-235),49),
                'deck':((212,341,-201),(360,437,-565),42) if seat else
                       ((206,111,-200),(350,220,-540),44),
                'wall':((46,47,-123),(431,253,-389),57),
                'rail':((-74,42,45),(-416,270,-137),61),
                'seat':((-72,597,-73),(0,-41,-337),72),
                'left':((-142,389,-563),(-162,661,-826),56),
                'floor':((142,389,-563),(162,661,-826),56),
                'pad':((172,374,-293),(64,-64,-544),51),
                'check':((0,0,18),(140,677,-433),17),
                'guard':((51,358,-264),(152,677,-438),34),
                'jet':((249,409,-397),(332,663,-498),46),
                'bank':((216,-221,-323),(355,-248,-510),63),
                'card':((45,294,43),(123,561,65),30),
                'paint':((92,243,-121),(203,686,-246),53),
                'brow':((0,0,50),(0,695,-110),31),
            })[pose]
            r,f,u=[a-b for a,b in zip(aim,offset)]
            pitch,yaw=degrees(atan2(u,hypot(r,f))),degrees(atan2(r,f))
        rig.view(key,seat,offset,pitch,fov,size,yaw)
        row = rig.data['frames'][key]
        if COVERS:
            row['service_hidden']=covers.omit(seat,pose)
            for name in row['service_hidden']:
                rig.lens.hide_component(rig.models[name])
        row.update(state=tag,occupied=all(c.is_visible() for c in body),hood=rig.models['E3_RubberHood'].is_visible(),
                   mirrors=sorted(mirrors.update(rig.lens)))
        assert row['occupied']==bool(seat) and row['hood']==hood
        for _ in rig.snap(key):
            pass

    plans={
        'day':'throttle high aux monitor deck wall rail floor jet paint flight centre power foot',
        'stripe':'aux',
        'open':'aux',
        'rake':'rim paint wall rail pad floor',
        'night':'throttle high aux monitor deck jet port centre starboard',
        'bench':'throttle toe buckle high metal corner seat pad bank floor left wall rail deck foot pedals cushion head port power radios starboard centre lower flight grip',
    }
    if STUDY:
        plans['day']+=' eye hood eyeL eyeR leanL leanR scope cheek joint rocker sill aft starboard port'
        plans['bench']+=' actuator joint shell cheek sill heel lefttoe rocker portedge aft'
        plans['rake']+=' actuator cheek foot starboard throttle head'
        plans['night']+=' eyeL eyeR scope'
    if R2:
        # Fresh baseline for the packet under the same preview materials.
        plans={'day':'eye hood high','bench':'actuator joint shell cheek sill rocker portedge head cushion foot heel'}
    if OBLIQUE:
        plans={'bench':'portDown starDown pairDown'}
    if SURVEY:
        plans=coverage_views.plan()
    if SEAMS:
        plans=covers.plan() if COVERS else witness.plan(TRIAL)
        strokes={n:(rig.cockpit[n].relative_location.copy(),rig.cockpit[n].get_world_location())
                 for prefix in ('','Rear_') for n in (prefix+'gear_downlock_override',prefix+'ArrestingHook_Plunger',prefix+'rudder_pedal_adjust')}
        for suffix in ('','_001'):
            for side in 'lr':
                name='engine_start_'+side+'_btn'+suffix
                button=rig.cockpit[name]
                strokes[name]=(button.relative_location.copy(),button.get_world_location())
    if JOINS:
        plans={'night':'eyeL throttle','darkPlate':'throttle','darkGlass':'eyeL',
               'bench':' '.join(coverage_views.joins(0)),
               'allLamps':'annunciators','mid':'portStay','closed':'portStay','pressed':'release'}
        homes={name:(rig.cockpit[name].relative_location.copy(),rig.cockpit[name].get_world_location()) for name in
               ('ArrestingHook_Plunger','Rear_ArrestingHook_Plunger')}
        # Prove that each of the 110 independent editor materials
        # follows its assigned channel. No runtime input is simulated.
        probe=condition('day')
        observed=[]
        for cid in sorted(materials.lamps):
            probe.update(lamps=[cid],lamp_power=1.)
            materials.set(probe)
            active=[k for k,m in materials.lamps.items()
                    if m.get_scalar_parameter_value('Level')>.5]
            assert active==[cid],(cid,active)
            observed.append(cid)
        rig.data['isolated_lamps']=observed
    if PROOF:
        plans={'grazing':'camera slot mount marks heelSheen hook rearface tandem underside panelEdge',
               'clay':'camera marks acquisition underside hook tandem back cushion rearface'}
    if os.environ.get('OCS_P3_FOCUS')=='1' and not SURVEY:
        assert STUDY
        plans={'day':'high cheek', 'rake':'head pad', 'bench':'seat cushion heel foot head high cheek rail'}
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
        for seat in (0,1):
            for c in body:
                c.set_visibility(bool(seat))
            materials.views.capture(mirrors)
            if FEET and tag=='bench':
                shot(seat,'heel')
                shot(seat,'lefttoe')
            for pose in poses.split():
                shot(seat,pose)
            if R2 or SURVEY:
                continue
            if tag in ('day','stripe','open'):
                shot(seat,'sleeve')
            if not seat and tag=='day':
                shot(0,'type')
                shot(0,'boost')
                shot(0,'bankeye')
            if STUDY and tag=='day':
                for focus in (('micLook',) if seat else ('micLook','tempLook','jetLook')):
                    for side in 'LR':
                        shot(seat,focus+side)
            if tag in ('day','night','rake'):
                if seat:
                    shot(1,'brow')
                else:
                    shot(0,'guard')
                    shot(0,'check')
                    shot(0,'card')
    materials.views.release()
    mirrors.release()
    ue.RenderingLibrary.release_render_target2d(rig.target)
    (OUT/(PREFIX+'run.json')).write_text(json.dumps(rig.data,indent=2))


if __name__=='__main__':
    if os.environ.get('OCS_HERO_PASS'):
        capture()
    else:
        launch()
