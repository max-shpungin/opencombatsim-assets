# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Offscreen Interchange import and playback in the existing UE 5.9 rig."""
import json
import math
import os
from pathlib import Path
import sys
import subprocess
import time
import uuid

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
HARNESS=ROOT/'prototypes'/'ue5_harness'
sys.path[:0]=[str(HERE),str(HARNESS),str(ROOT/'tools'/'proto')]
from reader import Clip, digest, OUT, OLD, V7, MOVE, unpack
from cameras import shots
import deformation


def launch():
    from ue5_env import resolve_ue5_root
    args=sys.argv[1:]
    which=args.pop(0)
    assert which in ('baseline','optics','v8','stock','bench','reference','previous','taxi','grid','ink')
    dest=OUT/('ue'+uuid.uuid4().hex[:9])/'detail'
    dest.mkdir(parents=True)
    env=dict(os.environ,OCS_INSPECT=str(dest),F5_CASE=which,F5_GROUPS=','.join(args))
    print(dest,flush=True)
    cmd=[resolve_ue5_root()['editor_cmd'],str(HARNESS/'OCSParity.uproject'),
         '-ExecutePythonScript='+str(Path(__file__).resolve()),'-RenderOffscreen',
         '-unattended','-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog',
         '-stdout','-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics']
    (dest/'command.json').write_text(json.dumps([cmd,which,args],indent=2))
    with (dest/'editor.log').open('wb') as log:
        result=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=7200)
    log=(dest/'editor.log').read_bytes()
    if not (dest/'run.json').exists() or result.returncode:
        print('\n'.join(line.decode(errors='replace') for line in log.splitlines()
                        if b'Error:' in line or b'Traceback' in line)[-2500:])
        raise RuntimeError(result.returncode)
    assert b'Failed to compile Material' not in log
    data=json.loads((dest/'run.json').read_bytes())
    assert digest(Path(data['file']))==data['sha256']
    print(which,len(data['frames']),data['sha256'])


def audit(rig,doc,parts):
    ue=rig.ue
    check=dict(nodes=len(doc['nodes']),missing=[],differences=[],motion=0,keys=0,max_error_cm=0.,slots={})
    parents={i:n['name'] for n in doc['nodes'] for i in n.get('children',[])}
    for i,n in enumerate(doc['nodes']):
        name=n['name']
        c=parts.get(name)
        if not c:
            check['missing'].append(name)
            continue
        if i in parents and c.get_attach_parent()!=parts[parents[i]]:
            check['differences'].append([name,'parent'])
        x,y,z=n.get('translation',[0,0,0])
        err=math.dist(rig.scene.position(c.relative_location),[100*x,100*z,100*y])
        check['max_error_cm']=max(err,check['max_error_cm'])
        if err>.001 or rig.scene.position(c.relative_scale3d)!=[1,1,1]:
            check['differences'].append([name,'scale or translation'])
        user=c.get_asset_user_data_of_class(ue.InterchangeUserData)
        tags={str(k):str(v) for k,v in user.get_editor_property('metadata').items()} if user else {}
        for field,k in [('ocs_motion','motion'),('ocs_part','keys')]:
            value=n.get('extras',{}).get(field)
            if value:
                if tags.get(field)==value:
                    check[k]+=1
                else:
                    check['differences'].append([name,field])
        if 'mesh' in n:
            check['slots'][name]=[c.get_material(j).get_name() for j in range(c.get_num_materials())]
        if name.startswith(('Gauge_','GroundSafety_','ServiceGauge_')):
            c.set_visibility(False)
    (rig.out/'check.json').write_text(json.dumps(check,indent=2))
    assert not check['missing'] and not check['differences'],check['missing']+check['differences']
    return check


def apply_pose(ue,parts,pose):
    for (name,field),v in pose.items():
        if name not in parts:
            continue
        c=parts[name]
        if field=='weights':
            assert isinstance(c,ue.SkeletalMeshComponent),name
            deformation.set_weight(ue,c,name,v[0])
        if field=='scale':
            assert name=='Chute_Link'
            c.set_relative_scale3d(ue.Vector(v[0],v[2],v[1]))
        if field=='translation':
            x,y,z=v
            if name=='F5E_1986':
                c.set_world_location(ue.Vector(-z*100,x*100,y*100),False,True)
            else:
                c.set_relative_location(ue.Vector(x*100,z*100,y*100),False,True)
        if field=='rotation':
            x,y,z,w=v
            q=ue.Quat(-x,-z,-y,w)
            if name=='F5E_1986':
                k=math.sqrt(.5)
                q=ue.Quat(k*(-x+z),k*(-z-x),k*(-y+w),k*(w+y))
                c.set_world_rotation(q.rotator(),False,True)
            else:
                c.set_relative_rotation(q.rotator(),False,True)


def playback_audit(rig,parts,clip):
    maxima={}
    def delta(n,field,command,actual):
        d=math.dist(command,actual)
        if field=='rotation':d=min(d,math.dist(command,[-v for v in actual]))
        if field not in maxima or d>maxima[field]['distance']:
            maxima[field]=dict(distance=d,name=n,t=t,command=command,actual=actual)
    count=0
    times=(0.,1.22,2.6,4.92,5.,6.4,8.5,12.5,15.89,17.93,18.82,21.,24.44,27.1,29.5,
              31.8,34.91,36.6,38.71,39.65,40.26,40.59,41.69,42.,45.42,47.18,48.6,49.,
              57.76,63.,71.69,77.51,80.82,88.6,92.4,98.41,102.,107.35,109.8,114.,118.)
    if clip.end==16.:
        times=tuple(sorted({i/8. for i in range(129)}|{.42,1.83,2.36,4.2,7.45,9.38,10.84,12.1,13.62,14.07,15.65}))
    assert max(times)==clip.end
    for t in times:
        target=clip.pose(t)
        apply_pose(rig.ue,parts,target)
        yield
        for (n,field),v in target.items():
            c=parts[n]
            count+=1
            if field=='weights':
                delta(n,field,v,[deformation.read(c,n)])
            elif field=='translation':
                x,y,z=v
                tr=c.get_world_transform().translation if n=='F5E_1986' else c.relative_location
                delta(n,field,(-z,x,y) if n=='F5E_1986' else (x,z,y),[tr.x*.01,tr.y*.01,tr.z*.01])
            elif field=='scale':
                x,y,z=v
                tr=c.relative_scale3d
                delta(n,field,(x,z,y),[tr.x,tr.y,tr.z])
            elif field=='rotation':
                x,y,z,w=v
                q=c.get_world_transform().rotation if n=='F5E_1986' else c.relative_rotation.quaternion()
                g=rig.ue.Quat(-x,-z,-y,w)
                if n=='F5E_1986':
                    g=rig.ue.Quat(0,0,math.sqrt(.5),math.sqrt(.5))*g
                delta(n,field,[g.x,g.y,g.z,g.w],[q.x,q.y,q.z,q.w])
    (rig.out/'readback.json').write_text(json.dumps(dict(tests=count,maxima=maxima,times=times),indent=2))


def check_render_mesh(rig,parts,all_meshes):
    ue=rig.ue
    result={}
    for name,c in parts.items():
        if not isinstance(c,ue.StaticMeshComponent) or not c.static_mesh:continue
        if not all_meshes and name!='Airframe':continue
        samples=[]
        count=0
        triangles=0
        for i in range(c.get_num_materials()):
            vs,idx,ns,uv,ts=ue.ProceduralMeshLibrary.get_section_from_static_mesh(c.static_mesh,0,i)
            count+=len(ts)
            triangles+=len(idx)//3
            bad=set()
            for j,t in enumerate(ts):
                x=t.tangent_x
                if max(abs(x.x),abs(x.y),abs(x.z))<.0001 or max(abs(ns[j].x),abs(ns[j].y),abs(ns[j].z))<.0001:
                    bad.add(j)
            if not bad:continue
            for start in range(0,len(idx),3):
                row=[idx[start+k] for k in range(3)]
                if set(row)&bad:
                    samples.append(dict(material=c.get_material(i).get_name(),
                           vertices=[rig.scene.position(vs[j]) for j in row],
                           normals=[rig.scene.position(ns[j]) for j in row],
                           uv=[[uv[j].x,uv[j].y] for j in row],
                           tangent=[rig.scene.position(ts[j].tangent_x) for j in row]))
        result[name]=dict(corners=count,triangles=triangles,hits=len(samples),witness=samples[:32])
    (rig.out/'render_mesh.json').write_text(json.dumps(result,indent=2))


def review(rig):
    ue=rig.ue
    case=os.environ['F5_CASE']
    groups=os.environ['F5_GROUPS'].split(',')
    old=case in ('baseline','optics','previous')
    model=(OLD if old else OUT)/'F5E.glb'
    motion=V7/'F-5E-1986-Exterior-Motion-v7.glb' if old or case=='bench' else OUT/MOVE
    if case=='ink':model=OUT/'ink'/'F5E.glb'
    if case=='taxi':
        from taxi import TURN
        motion=OUT/TURN
    # The final film and clock jobs import the very same static aircraft
    # as the viewer. Earlier fixture shots retain their source provenance.
    clean=case in ('v8','taxi') and any(
        g in ('aircraft','run','slow','run_angles','slow_angles','turn','walk','film','details','surface') or g.startswith('quad') for g in groups)
    if clean:
        from reader import PARK
        model=OUT/PARK
        rig.data['aircraft_only']=True
    doc,_=unpack(model)
    if clean:
        assert not any(n['name'].startswith(('Gauge_','GroundSafety_','ServiceGauge_')) for n in doc['nodes'])
        assert len(doc['nodes'])==379
    if old:
        assert digest(model)==json.loads((V7/'manifest.json').read_bytes())['source']
    if case=='previous':
        from reader import save
        assert digest(motion)==json.loads((V7/'manifest.json').read_bytes())['sha256'][motion.name]
        doc,blob=unpack(motion)
        del doc['animations']
        model=rig.out/'F5E.glb'
        save(doc,blob,model)
    clip=Clip(motion)
    rig.initialize(model)
    parts={a.get_actor_label():a.get_component_by_class(ue.SceneComponent) for a in rig.actors.get_all_level_actors()}
    checks=audit(rig,doc,parts)
    if 'additional' in groups:
        import additional
        additional.inspect_materials(rig,parts)
    if not old:
        deformation.bind(rig,doc,parts)
        for n in deformation.WHEELS.values():
            idle=deformation.read(parts[n],n)
            rig.data.setdefault('initial_morphs',{})[n]=idle
            assert abs(idle)<.00001,(n,idle)
    absent=sorted({n for n,k in clip.channels if n not in parts})
    assert old or case=='bench' or not absent,absent
    rig.data.update(file=str(model),sha256=digest(model),case=case,groups=groups,
                    motion=digest(motion),unavailable=absent,checks=checks)
    if case=='reference':
        # Compare to the actual P-08 GLB in the same airframe. Keep one
        # sight glass, the same source supports, same hood and seat.
        ref=next(HERE.parents[1].glob('p08*/*.glb'))
        before=set(rig.actors.get_all_level_actors())
        rig.import_kit('p08',ref)
        hero={a.get_actor_label():a.get_component_by_class(ue.SceneComponent)
              for a in rig.actors.get_all_level_actors() if a not in before}
        root=hero['F5E_FrontMainPanel']
        root.set_world_location(ue.Vector(239.05,0.,217.8),False,True)
        for name,c in hero.items():
            if name.startswith('OpticalSight_CombinerGlass'):
                c.set_visibility(False)
        for name,c in parts.items():
            if name.startswith('StationView_E3'):c.set_visibility(False)
        rig.data['reference']=dict(name=ref.name,sha256=digest(ref),
             root_cm=rig.scene.position(root.get_world_location()))
    if case in ('optics','v8','bench','reference','taxi','grid','ink'):
        trial=any(group.endswith('_probe') or group=='rear_reference' for group in groups)
        if trial or case=='taxi':
            import optics
        else:
            import bow_glass as optics
        rig.data['glass_response']=dict(model='study' if trial else optics.__name__,
               applied_to=['Glazing','Canopy'],coordinates='UE world, aircraft parked on apron for canopy actuation')
        update=optics.apply(parts)
        if 'Light_Landing_L' in parts:
            import light_editor
            illumination=light_editor.install(rig,parts,doc,case=='taxi')
        if case=='taxi':
            from turn_editor import pavement
            pavement(rig)
        if case in ('grid','ink') or case=='v8' and 'full_buffers' in groups:
            import precision
            precision.inspect(rig,doc,parts)
        if case=='grid':
            import grid
            grid.display(rig,doc,parts)
        ue.AutomationLibrary.finish_loading_before_screenshot()
    else:
        update=lambda l,d:None
    from ue_illumination import place
    bounce=place(rig.scene,ue.DirectionalLight,ue.DirectionalLightComponent,
               rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm((780,385,435)),ue.Vector()))
    bounce.set_light_color(ue.LinearColor(.91,.95,1.,1.))
    bounce.set_cast_shadows(False)
    bounce.set_specular_scale(.09)
    # Supplement the daylight canopy orbits and the sky-lit hood shots. Leave the registered
    # comparison rig untouched and make no change during either shot.
    apron_fill=None
    if any(g in ('walk','film','details','run','slow','run_angles','slow_angles') or g.startswith('quad') for g in groups):
        apron_fill=place(rig.scene,ue.DirectionalLight,ue.DirectionalLightComponent,
                 rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm((-810,290,405)),ue.Vector()))
        apron_fill.set_light_color(ue.LinearColor(.82,.91,1.,1.))
        apron_fill.set_cast_shadows(False)
        apron_fill.set_specular_scale(0.)
        rig.data['ramp_diffuse']=dict(from_rfu=[-810,290,405],rgb=[.82,.91,1.],specular=0.,shadow=False)
    hemisphere=[]
    def set_camera(key,v,size=(1920,1080)):
        rig.plane.set_actor_location(ue.Vector(0,0,-6000 if v['air'] else 0),False,True)
        bounce.set_intensity(v['light']*(.79 if v['rig']=='sky' else 0.))
        if v.get('ramp_fill'):assert apron_fill
        if apron_fill:apron_fill.set_intensity(v['light']*v.get('ramp_fill',0.))
        hangar=v['rig']=='hangar'
        if hangar and not hemisphere:
            for position in ((-850,450,305),(850,-450,-305),(-250,250,850),(250,-250,-850)):
                fill=place(rig.scene,ue.DirectionalLight,ue.DirectionalLightComponent,
                   rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm(position),ue.Vector()))
                fill.set_cast_shadows(False)
                fill.set_specular_scale(.04)
                hemisphere.append(fill)
        for fill in hemisphere:fill.set_intensity(.265*v['light'] if hangar else 0.)
        direction=(-740,-500,210) if v['rig']=='rake' else (-460,320,840)
        main=rig.lights[0][0]
        # The 52 m front register lies beyond the original 50 m shadow
        # range. Keep the original light for comparisons and make a second
        # matched set with full receiver coverage and closer bias.
        ramp=v.get('apron',False)
        reach=8400. if ramp and v.get('range_m',0)>34. else 5000.
        main.set_dynamic_shadow_distance_movable_light(reach)
        main.set_shadow_bias(.29 if ramp else .5)
        main.set_world_rotation(ue.MathLibrary.find_look_at_rotation(rig.scene.cm(direction),ue.Vector()),False,True)
        rig.light(v['light'])
        update(v['light'],[direction[1],direction[0],direction[2]])
        rig.view(key,None,v['eye_rfu_mm'],v['pitch'],v['hfov'],yaw=v['yaw'],size=size)
        rig.data['frames'][key].update(v,shadow_range_m=reach/100,key_shadow_bias=.29 if ramp else .5)
        if 'Light_Landing_L' in parts and case in ('v8','bench','reference','taxi','grid','ink'):
            rig.data['frames'][key]['lamps']=illumination(v['t'])
    # Cross-check the direct import against the matching inspection poses
    # once, before the first four-view camera pass.
    work=['readback','aircraft',*groups] if clean and 'quad0' in groups else groups
    for group in work:
        if group.startswith(('quad','turn')) or group in ('surface','walk','preview','run','slow','film','details','trial','probe_clip','run_angles','slow_angles','timing','timing_detail'):
            from cinema import play
            yield from play(rig,group,parts,clip,set_camera,apply_pose,illumination)
            continue
        if group=='readback':
            yield from playback_audit(rig,parts,clip)
            continue
        if group in ('buffers','full_buffers'):
            check_render_mesh(rig,{n:parts[n] for n in checks['slots']},group=='full_buffers')
            continue
        if group=='aircraft':
            assert clean
            full={name:v for g in ('apron','register','aerial','compare') for name,v in shots(g).items()}
            targets={name:full[name] for name in ('ramp_stance','ramp_side','ramp_front','at_open',
                         'at_nosegear','at_transit','at_underside','aerial_belly','e3_shut')}
        else:
            targets=deformation.views() if group=='footprint' else shots(group,old)
        if group=='apron_test':
            from turn_editor import aim
            targets={f'{cam}_{t:02}':aim(cam,t) for cam in ('tower','dolly','tyre','mains','pass')
                     for t in (0,3,5,8,10,12,16)}
        assert targets,group
        for key,v in targets.items():
            if case=='previous':
                # Only states available to the 46 s rig. Never present its
                # end pose as a service or alternate demonstration.
                if v['t']>46:continue
                if key in ('ns_clean','ms_clean','seam_shut','cut_shut'):v['t']=20.5
            state=clip.pose(v['t'])
            if 'override' in v:
                assert group=='footprint'
                name,weight=v['override']
                state[name,'weights']=[weight]
            apply_pose(ue,parts,state)
            if 'GroundSafety_Hook' in parts:
                parts['GroundSafety_Hook'].set_visibility(key in ('pin_inhibit','pin_reverse','pin_face'))
            if 'ServiceGauge_Air' in parts:
                parts['ServiceGauge_Air'].set_visibility(key=='hose_fit')
            set_camera(key,v)
            eye=rig.scene.position(parts['DesignEye_0'].get_world_location())
            rig.data['frames'][key]['eye_cm']=eye
            if not v['t']:
                assert math.dist(eye,[169.05,0,217.8])<.001,eye
            yield from rig.snap(key)
    (rig.out/'run.json').write_text(json.dumps(rig.data,indent=2))


if 'OCS_INSPECT' in os.environ:
    import inspection_editor as rig
    rig.iterator=review(rig)
elif __name__=='__main__':
    launch()
