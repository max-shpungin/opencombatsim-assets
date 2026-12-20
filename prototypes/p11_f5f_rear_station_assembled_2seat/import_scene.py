"""Run inside the content-only UE editor. Audit actual imported components.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import uuid
import unreal as ue

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent/'ue5_harness')]
from capture import export_png
from views import VIEWS, PAIRS, PANEL_DETAILS, HATCH_POSES

actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
source = HERE/'f5f_2seat.glb'
raw = source.read_bytes()
doc = json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])


def position(v):
    return [round(i,6) for i in (v.x,v.y,v.z)]


def cm(p):
    x,y,z = p
    return ue.Vector(y/10,x/10,z/10)


def setup_camera():
    # Only the key scatters through the atmosphere. Keep the other two
    # lights as restrained studio fills in the cockpit.
    actors.spawn_actor_from_class(ue.SkyAtmosphere,ue.Vector(),transient=True)
    for vector,energy,rgb,spec in [
        ((460,-320,840),1.92,(1.,.96,.89),1.),
        ((-650,-850,150),.38,(.85,.92,1.),.15),
        ((-400,350,-650),.34,(.8,.87,1.),0.)]:
        rot = ue.MathLibrary.find_look_at_rotation(cm(vector),ue.Vector())
        a = actors.spawn_actor_from_class(ue.DirectionalLight,ue.Vector(),rot,transient=True)
        light = a.get_component_by_class(ue.DirectionalLightComponent)
        light.set_mobility(ue.ComponentMobility.MOVABLE)
        light.set_atmosphere_sun_light(spec==1.)
        light.set_intensity(energy)
        light.set_light_color(ue.LinearColor(*rgb,1.))
        light.set_specular_scale(spec)
        light.set_cast_shadows(False)
    env = actors.spawn_actor_from_class(ue.SkyLight,ue.Vector(0,0,200),transient=True)
    sky = env.get_component_by_class(ue.SkyLightComponent)
    sky.set_mobility(ue.ComponentMobility.MOVABLE)
    sky.set_editor_property('source_type',ue.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sky.set_lower_hemisphere_color(ue.LinearColor(.075,.095,.12,1.))
    sky.set_intensity(.66)
    # UE 5.9 skips the real-time main-view pass for SceneCapture2D.
    # Refresh the movable captured scene explicitly in the offscreen editor.
    sky.set_real_time_capture(False)
    sky.set_editor_property('sky_distance_threshold',120.)
    ue.AutomationLibrary.finish_loading_before_screenshot()
    sky.recapture_sky()
    ue.SystemLibrary.execute_console_command(world,'r.SkylightRecapture')
    camera = actors.spawn_actor_from_class(ue.SceneCapture2D,ue.Vector(),transient=True)
    lens = camera.get_component_by_class(ue.SceneCaptureComponent2D)
    lens.capture_every_frame = lens.capture_on_movement = False
    lens.capture_source = ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    target = ue.RenderingLibrary.create_render_target2d(world,1200,800,ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    lens.texture_target = target
    ue.SystemLibrary.execute_console_command(world,'r.Tonemapper.Quality 2')
    ue.AutomationLibrary.finish_loading_before_screenshot()
    return camera, lens, target


def frame_view(camera, lens, key):
    _,eye,aim,fov = VIEWS[key]
    lens.fov_angle = math.degrees(2*math.atan(1.5*math.tan(math.radians(fov/2))))
    rot = ue.MathLibrary.find_look_at_rotation(cm(eye),cm(aim))
    camera.set_actor_location_and_rotation(cm(eye),rot,False,True)


def hatch_study(components,camera,lens,target):
    """Drive the imported chains on their actual parents. All Blender and
    glTF distances are converted to the same Unreal editor centimetres.
    """
    sys.path.insert(0,str(HERE.parents[1]/'tools'/'blender'/'f5e_cockpit'))
    from f2_kinematics import CHAINS,PIVOTS,motion,turn
    errors = []
    def raise_hoods(front,rear):
        # Model X is UE local X before the import root's +90 yaw. An
        # outward-opening positive sweep is positive local UE roll.
        when = front,rear
        for chain,angle,seat in zip(CHAINS,when,('Front','Rear')):
            for name in chain:
                value = math.degrees(turn(name,angle))
                components[name].set_relative_rotation(ue.Rotator(roll=value),False,True)
            handle = components['CanopyHandle_'+seat]
            handle.set_relative_rotation(ue.Rotator(roll=45. if angle else 0.),False,True)
        for name,(theta,y,z) in motion(when).items():
            c,s = math.cos(theta),math.sin(theta)
            x,u,v = PIVOTS[name]
            expected = [(c*u-s*v+y)/10,x/10,(s*u+c*v+z)/10]
            obj = components[name]
            gap = math.dist(position(obj.get_world_location()),expected)
            delta = math.dist(position(obj.get_up_vector()),[-s,0,c])
            if gap>.001 or delta>.00001:
                raise ValueError((when,name,gap,delta,position(obj.get_up_vector())))
            errors.append((gap,delta))
    captures = {}
    for suffix,front,rear,cameras in HATCH_POSES:
        raise_hoods(front,rear)
        for key in cameras.split():
            frame_view(camera,lens,key)
            lens.capture_scene()
            ue.AutomationLibrary.finish_loading_before_screenshot()
            lens.capture_scene()
            label = key+'_'+suffix
            ue.RenderingLibrary.read_render_target_pixel(world,target,0,0)
            export_png(world,target,OUT/f'ue_{label}.png')
            captures[label] = dict(camera=key,front_deg=front,rear_deg=rear)
    raise_hoods(0,0)
    return dict(nodes=len(errors),max_origin_uu=max(v[0] for v in errors),
                max_up_vector_error=max(v[1] for v in errors),captures=captures)


def render(components):
    camera, lens, target = setup_camera()
    for key in PAIRS+PANEL_DETAILS:
        frame_view(camera, lens, key)
        lens.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(world,target,0,0)
        ue.AutomationLibrary.finish_loading_before_screenshot()
        lens.capture_scene()
        export_png(world,target,OUT/f'ue_{key}.png')
    study = hatch_study(components,camera,lens,target)
    ue.RenderingLibrary.release_render_target2d(target)
    return study


def lod0_stack(params):
    """Transient equivalent of the UE 5.9 GLB scene stack with direct LOD0 builds."""
    make_path = ue.SoftObjectPath
    assets = ue.InterchangeGenericAssetsPipeline()
    # Retain this installation's glTF *scene* behavior. The bare generic
    # pipeline bakes transforms and discards the articulated hierarchy.
    standard = ue.load_object(None, '/Interchange/Pipelines/DefaultGLTFSceneAssetsPipeline.DefaultGLTFSceneAssetsPipeline')
    for section, keys in (
        ('', ('asset_type_sub_folders', 'scene_name_sub_folder', 'use_source_name_for_asset', 'reimport_strategy')),
        ('common_meshes_properties', ('bake_meshes', 'recompute_normals',
             'convert_statics_with_animated_transform_to_skeletals',
             'convert_statics_with_morph_targets_to_skeletals')),
        ('material_pipeline', ('material_import',)),
        ('mesh_pipeline', ('fallback_collision_type', 'force_collision_primitive_generation',
             'one_convex_hull_per_ucx', 'import_geometry_caches')),
    ):
        src = standard.get_editor_property(section) if section else standard
        dst = assets.get_editor_property(section) if section else assets
        for key in keys:
            dst.set_editor_property(key, src.get_editor_property(key))
    mesh = assets.get_editor_property('mesh_pipeline')
    mesh.set_editor_property('build_nanite', False)
    assert not mesh.get_editor_property('build_nanite')
    paths = [make_path(assets.get_path_name())]
    for name in ('DefaultGLTFPipeline', 'DefaultSceneLevelPipeline'):
        paths.append(make_path(f'/Interchange/Pipelines/{name}.{name}'))
    params.set_editor_property('override_pipelines', paths)
    return assets


def audit(render_images=True):
    manager = ue.InterchangeManager.get_interchange_manager_scripted()
    params = ue.ImportAssetParameters()
    params.is_automated = True
    # Retain the transient pipeline until the synchronous import completes.
    pipeline = lod0_stack(params)
    before = set(actors.get_all_level_actors())
    dest = '/Game/P11/Run_'+uuid.uuid4().hex[:10]
    if not manager.import_scene(dest,manager.create_source_data(str(source)),params):
        raise RuntimeError('Interchange ImportScene failed')
    del pipeline
    ue.AutomationLibrary.finish_loading_before_screenshot()
    components = {a.get_actor_label():a.get_component_by_class(ue.SceneComponent)
                  for a in actors.get_all_level_actors() if a not in before}
    for c in components.values():
        c.set_mobility(ue.ComponentMobility.MOVABLE)
    components['Scene'].set_relative_rotation(ue.Rotator(yaw=90),False,True)
    nodes = doc['nodes']
    names = [n['name'] for n in nodes]
    parents = {names[i]:names[j] for j,n in enumerate(nodes) for i in n.get('children',[])}
    errors,bindings,normals,eyes,slots,distances = [],{}, {}, {}, {}, []
    instruments = {}
    instrument_seats = {}
    interaction_fields = 0
    portable, followers = {}, {}
    imported_nanite = 0
    for n in nodes:
        key = n['name']
        c = components.get(key)
        if not c:
            errors.append([key,'missing'])
            continue
        if c.get_attach_parent()!=components.get(parents.get(key,'Scene')):
            errors.append([key,'parent'])
        x,y,z = n.get('translation',[0,0,0])
        drift = math.dist(position(c.relative_location),[100*x,100*z,100*y])
        distances.append(drift)
        if drift>.001 or position(c.relative_scale3d)!=[1,1,1]:
            errors.append([key,'scale or translation',drift])
        if key in ('Shell_Front','Shell_Rear'):
            eyes[key] = position(c.get_world_location())
        expected = n.get('extras',{})
        follower = ('ocs_slide_driver' in expected or 'ocs_grip_driver' in expected or
                    ('ocs_canopy_law' in expected and 'ocs_control_id' not in expected))
        if 'ocs_control_id' in expected or 'ocs_instrument' in expected or follower:
            user = c.get_asset_user_data_of_class(ue.InterchangeUserData)
            fields = {str(k):str(v) for k,v in user.get_editor_property('metadata').items()} if user else {}
        if follower:
            actual = followers[key] = {}
            for tag,ref in expected.items():
                if not tag.startswith('ocs_'):continue
                value=fields.get(tag)
                if isinstance(ref,(int,float)) and value is not None:
                    value=float(value)
                    if math.isclose(value,ref,rel_tol=0,abs_tol=1.e-6):
                        value=ref
                actual[tag]=value
                if value!=ref:
                    errors.append([key,tag,value,ref])
        if 'ocs_instrument' in expected:
            source_text = fields.get('ocs_instrument','')
            try:
                record = json.loads(source_text)
            except ValueError:
                record = None
            if record!=json.loads(expected['ocs_instrument']):
                errors.append([key,'instrument mapping differs',source_text])
            instruments[key] = hashlib.sha256(source_text.encode()).hexdigest()
            station = fields.get('ocs_instrument_seat')
            if station is None or float(station)!=expected['ocs_instrument_seat']:
                errors.append([key,'instrument station differs',station])
            else:
                instrument_seats[key] = int(float(station))
        if 'ocs_control_id' in expected:
            actual = {}
            # UE represents glTF scalar metadata as strings. Keep full text on
            # all new selectors and dual-function pushlights, including JSON
            # labels. Imported portable fields below are also checked
            # against their source vector or Boolean, independently.
            assert all(tag in expected for tag in
                       ('ocs_control_id','ocs_control_kind','ocs_seat_id','ocs_sound_profile'))
            for tag,ref in expected.items():
                if not tag.startswith('ocs_') or isinstance(ref,(list,bool)):
                    continue
                value = fields.get(tag)
                if isinstance(ref,(int,float)) and value is not None:
                    value = float(value)
                    if math.isclose(value,ref,rel_tol=0,abs_tol=1e-6):
                        value = ref
                actual[tag] = value
                interaction_fields += 1
                if value!=ref:
                    errors.append([key,tag,value,ref])
            if 'ocs_press_x_m' in expected:
                vector = [actual['ocs_press_'+k+'_m'] for k in 'xyz']
                if vector!=expected.get('ocs_travel_m'):
                    errors.append([key,'press vector',vector])
                portable[key] = dict(ocs_travel_m=vector)
            if 'ocs_trigger_status' in expected:
                locked = actual['ocs_trigger_status']=='INOPERATIVE'
                if locked is not expected.get('ocs_inoperative'):
                    errors.append([key,'rear trigger status',locked])
                portable[key] = dict(ocs_inoperative=locked)
            bindings[key] = actual
        if not isinstance(c,ue.StaticMeshComponent):
            if 'mesh' in n:
                errors.append([key,'missing mesh'])
            continue
        mesh = c.static_mesh
        options = editor.get_nanite_settings(mesh)
        if options.enabled:
            imported_nanite += 1
            options.enabled = False
            editor.set_nanite_settings(mesh,options,True)
        for i in range(c.get_num_materials()):
            mat = c.get_material(i)
            if not mat:
                errors.append([key,'missing material',i])
                continue
            if key=='OpticalSight_CombinerGlass':
                slots[i] = mat.get_name()
            if isinstance(mat,ue.MaterialInstanceConstant):
                for param in mat.get_editor_property('texture_parameter_values'):
                    tex = param.parameter_value
                    if tex and tex.get_editor_property('compression_settings')==ue.TextureCompressionSettings.TC_NORMALMAP:
                        normals[tex.get_name()] = dict(flip_green=tex.get_editor_property('flip_green_channel'),
                                                       srgb=tex.get_editor_property('srgb'))
    ue.log(f"F2 Nanite-enabled meshes on import {imported_nanite}")
    if imported_nanite:
        errors.append(['direct LOD0 import', 'unexpected Nanite rebuilds', imported_nanite])
    report = dict(engine=ue.SystemLibrary.get_engine_version(),sha256=hashlib.sha256(raw).hexdigest(),
                  imported_nanite=imported_nanite,
                  method='InterchangeManager.import_scene',actors=len(components),source_nodes=len(nodes),
                  errors=errors,bindings=bindings,normal_maps=normals,combiner_materials=slots,
                  instrument_sha256=instruments,instrument_seats=instrument_seats,
                  interaction_fields=interaction_fields,portable_controls=portable,
                  followers=followers,
                  design_eye_uu=eyes,max_translation_error_uu=max(distances),uu_per_m=100,
                  frame='Scene yaw +90 degrees. World XYZ in cm = 100 * (-glTF Z, glTF X, glTF Y).')
    (OUT/'editor.json').write_text(json.dumps(report,indent=2))
    ue.log('F2 audit '+str(len(errors))+' errors '+str(errors[:4]))
    if render_images:
        report['hatch_study'] = render(components)
        (OUT/'editor.json').write_text(json.dumps(report,indent=2))


if __name__ == "__main__":
    audit()
