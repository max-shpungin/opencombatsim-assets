"""Registered stills of the transient UE environment, live optics and imported channels.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from array import array
from hashlib import sha256
import json
import math
import re

import unreal as ue


def render(scene,lens,target,rig,key):
    """Read back only after the current inputs and reflected views settle."""
    # These are independent stills. Start each shot at the same sample
    # phase even when the previous camera looked in a different direction.
    lens.set_editor_property('camera_cut_this_frame',True)
    for i in range(2):
        if rig is not None:
            rig.update(lens,key)
        lens.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(scene.world,target,0,0)
        if not i:
            ue.AutomationLibrary.finish_loading_before_screenshot()


def capture(scene,camera,lens,target,rig,key,output):
    render(scene,lens,target,rig,key)
    scene.export_png(scene.world,target,output)
    return sha256(output.read_bytes()).hexdigest()


def imported_finish(camera,lens,target,rig,root):
    """Photograph the unmodified Interchange materials before adding power.

    Keep the same observer, meter, sun and sky as the lit inspection views.
    The GLB is still at its exported rest pose with no simulated lamp drive.
    """
    scene=rig.scene
    root=root/'interchange'
    root.mkdir(exist_ok=True,parents=True)
    record=dict(sha256=rig.driver['model'],driver=rig.version,views={})
    sets=(('pilot_glint','pilot wso pilot_flight rear_flight fore_liner_l aft_liner_r'),
          ('pilot','pilot wso pilot_flight rear_flight camera_assembly instructor_aoa '
           'mag_card groove fore_liner_l aft_liner_r fore_port_lightplate aft_stbd_lightplate '
           'fore_knees aft_knees b8_trigger rear_b8 seat_load aft_seat_load power rear_fuel'))
    for key,views in sets:
        state=rig.driver['states'][rig.driver['views'][key]['signature']]
        rig.lights.apply(state,rig.components)
        # Include the two established engine close-ups from the full
        # editor list. Share their framing with the seated comparison.
        for name in views.split()+['engines','aft_engines']:
            entry=rig.driver['views'].get(name,dict(key=name))
            pose=projection(scene,camera,lens,entry)
            filename=name+('_glint' if key=='pilot_glint' else '')
            checksum=capture(scene,camera,lens,target,None,name,root/(filename+'.png'))
            record['views'][filename]=dict(camera=entry['key'],pose=pose,lighting=key,sha256=checksum)
    lens.set_editor_property('override_custom_near_clipping_plane',False)
    (root/'stock.json').write_text(json.dumps(record,indent=2)+'\n','utf8')


def projection(scene,camera,lens,entry):
    """Use the exact WebGL observer, including a translated eye or an open hood."""
    eye,aim,angle=scene.VIEWS[entry['key']][1:]
    options=entry.get('options',{})
    def point(name,default):
        if name not in options:
            return scene.cm(default)
        x,y,z=options[name]
        return ue.Vector(-100*z,100*x,100*y)
    observer=point('eye',eye)
    target=point('target',aim)
    fov=options.get('fov',angle)
    near=100*options.get('near',.003)
    lens.fov_angle=math.degrees(2*math.atan(1.5*math.tan(math.radians(fov/2))))
    lens.set_editor_property('override_custom_near_clipping_plane',True)
    lens.set_editor_property('custom_near_clipping_plane',near)
    rot=ue.MathLibrary.find_look_at_rotation(observer,target)
    camera.set_actor_location_and_rotation(observer,rot,False,True)
    p=scene.position(lens.get_world_location())
    d=scene.position(lens.get_forward_vector())
    axis=scene.position(target-observer)
    direction=[v/math.hypot(*axis) for v in axis]
    distance=lens.get_editor_property('custom_near_clipping_plane')
    measured=math.degrees(2.*math.atan(math.tan(math.radians(lens.fov_angle/2))/1.5))
    assert math.dist(d,direction)<.00001 and math.dist(p,scene.position(observer))<.0001
    assert abs(distance-near)<.00001 and abs(measured-fov)<.00002
    return dict(eye_cm=p,forward=d,vertical_deg=measured,near_cm=distance)


def channels(scene,camera,lens,target,root,phase):
    """G-buffer before and after the transient materials. Opaque objects only."""
    root.mkdir(exist_ok=True,parents=True)
    source=lens.capture_source
    lens.capture_source=ue.SceneCaptureSource.SCS_BASE_COLOR
    # Raw albedo is linear before the hardware sRGB write. Unlike final
    # LDR, it needs the conversion. Keep a dedicated target for it.
    persist=lens.get_editor_property('always_persist_rendering_state')
    lens.set_editor_property('always_persist_rendering_state',False)
    albedo=ue.RenderingLibrary.create_render_target2d(scene.world,1200,800,ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    lens.texture_target=albedo
    base={}
    for name in ('pilot','wso','pilot_flight','camera_head','groove','mag_card','power','rear_thumb',
                 'fore_liner_l','aft_liner_r','fore_port_lightplate','aft_stbd_lightplate',
                 'fore_knees','aft_knees','b8_trigger','rear_b8','seat_load','aft_seat_load'):
        scene.frame_view(camera,lens,name)
        key=phase+'_base_'+name
        base[name]=capture(scene,camera,lens,albedo,None,key,root/(key+'.png'))
    rt=ue.RenderingLibrary.create_render_target2d(scene.world,1200,800,ue.TextureRenderTargetFormat.RTF_RGBA16F)
    lens.texture_target=rt
    ue.RenderingLibrary.release_render_target2d(albedo)
    lens.capture_source=ue.SceneCaptureSource.SCS_NORMAL
    scene.frame_view(camera,lens,'groove')
    lens.capture_scene()
    ue.RenderingLibrary.read_render_target_pixel(scene.world,rt,0,0)
    ue.AutomationLibrary.finish_loading_before_screenshot()
    lens.capture_scene()
    values={}
    # The Blueprint pixel-area function accepts an origin and a size.
    # Values are signed world normals from a floating-point render target.
    for y in (410,425):
        readings=ue.RenderingLibrary.read_render_target_raw_pixel_area(scene.world,rt,586,y,28,6,False)
        assert len(readings)==168
        values[y]=[[v.r,v.g,v.b] for v in readings]
    lens.capture_source=source
    lens.texture_target=target
    lens.set_editor_property('always_persist_rendering_state',persist)
    ue.RenderingLibrary.release_render_target2d(rt)
    return dict(base=base,groove=values)


def reflected_depth(scene,rig,name,key,root):
    """Read the exact axial depth field used by the curved reflection shader."""
    match=re.fullmatch(r'(front|rear)([LR])_h[0-3]_eye[0-9]+',name)
    if not match:
        return None
    slot=2*int(match[1]=='rear')+int(match[2]=='R')
    assert slot in rig.activity[key],(name,slot)
    target=rig.mirrors.lenses[slot].target
    samples=array('f')
    for top in range(0,512,64):
        colors=ue.RenderingLibrary.read_render_target_raw_pixel_area(scene.world,target,0,top,512,64,False)
        assert len(colors)==512*64
        samples.extend(c.a for c in colors)
    raw=samples.tobytes()
    assert len(raw)==512*512*4
    (root/(name+'_depth.f32')).write_bytes(raw)
    return dict(slot=slot,size=[512,512],sha256=sha256(raw).hexdigest())


def calibrated_views(scene,camera,lens,target,rig,root,original):
    """Revisit a mixed sequence and read the unencoded tonemapper output."""
    assert lens.capture_source==ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    assert lens.get_editor_property('always_persist_rendering_state')
    assert target.get_editor_property('render_target_format')==ue.TextureRenderTargetFormat.RTF_RGBA8
    assert not target.get_editor_property('srgb')
    gamma=target.get_editor_property('target_gamma')
    post=lens.get_editor_property('post_process_settings')
    for field in ('auto_exposure_method','auto_exposure_bias','auto_exposure_apply_physical_camera_exposure','film_toe'):
        assert post.get_editor_property('override_'+field),field
    assert post.get_editor_property('auto_exposure_method')==ue.AutoExposureMethod.AEM_MANUAL
    assert not post.get_editor_property('auto_exposure_apply_physical_camera_exposure')
    info=dict(source=str(lens.capture_source),target=str(target.get_editor_property('render_target_format')),
              gamma=gamma,bias=post.get_editor_property('auto_exposure_bias'),toe=post.get_editor_property('film_toe'),
              method=str(post.get_editor_property('auto_exposure_method')),repeat={},linear={})
    rt=ue.RenderingLibrary.create_render_target2d(scene.world,1200,800,ue.TextureRenderTargetFormat.RTF_RGBA16F)
    repeat=root/'repeat'
    repeat.mkdir(exist_ok=True)
    sequence=('pilot','wso','pilot_flight','seat_load','groove','down_lights_test','inner_r_glint','pilot_night',
              'pilot_dark','pilot_pool_wide','pilot_pool_press')
    for name in reversed(sequence):
        rig.apply(name)
        projection(scene,camera,lens,rig.driver['views'][name])
        digest=capture(scene,camera,lens,target,rig,'repeat_'+name,repeat/(name+'.png'))
        info['repeat'][name]=digest
        assert digest==original[name]['sha256'],name
        lens.capture_source=ue.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR
        lens.texture_target=rt
        render(scene,lens,rt,rig,'float_'+name)
        x,y=(520,380) if name=='inner_r_glint' else (565,312)
        colors=ue.RenderingLibrary.read_render_target_raw_pixel_area(scene.world,rt,x,y,28,9,False)
        assert len(colors)==28*9
        info['linear'][name]=dict(x=x,y=y,width=28,height=9,rgb=[[v.r,v.g,v.b] for v in colors])
        lens.capture_source=ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        lens.texture_target=target
    ue.RenderingLibrary.release_render_target2d(rt)
    return info


def record(scene,camera,lens,target,rig,root,channels_before):
    sampling=dict(max_anisotropy=ue.SystemLibrary.get_console_variable_int_value('r.MaxAnisotropy'),
                  bias=ue.SystemLibrary.get_console_variable_float_value('r.MipMapLODBias'),
                  samplers=[])
    for (_,mapped,_),graph in rig.graphs.items():
        if mapped:
            for name in ('Chart','Response','Detail'):
                sample=graph.inputs[name]
                mode=sample.get_editor_property('mip_value_mode')
                source=sample.get_editor_property('sampler_source')
                assert mode==ue.TextureMipValueMode.TMVM_NONE
                assert source==ue.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
                sampling['samplers'].append(dict(channel=name,source=str(source),mode=str(mode)))
    assert sampling['samplers']
    descriptor=dict(input_sha256=rig.version,sha256=rig.driver['model'],addresses=rig.addresses,
                    channels=dict(stock=channels_before,physical=channels(scene,camera,lens,target,root,'physical')),
                    sampling=sampling,views={})
    for name,entry in rig.driver['views'].items():
        assert name.replace('_','').isalnum()
        rig.apply(name)
        geometry=rig.check_frame(name)
        pose=projection(scene,camera,lens,entry)
        key='survey_'+name
        digest=capture(scene,camera,lens,target,rig,key,root/(name+'.png'))
        depth=reflected_depth(scene,rig,name,key,root)
        descriptor['views'][name]=dict(signature=entry['signature'],camera=pose,sha256=digest,
                                       geometry=geometry,mirrors=rig.activity[key],depth=depth)
        ue.log('P11 paired surface '+name)
    descriptor['transfer']=calibrated_views(scene,camera,lens,target,rig,root,descriptor['views'])
    lens.set_editor_property('override_custom_near_clipping_plane',False)
    rig.apply('pilot')
    descriptor['home']=rig.check_frame('pilot')
    (root/'physical.json').write_text(json.dumps(descriptor,indent=1)+'\n','utf8')
    return descriptor
