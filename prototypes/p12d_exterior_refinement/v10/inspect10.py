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
from paths10 import *
from reader import Clip
from angles10 import views
import deformation
import math


def review(rig):
    ue=rig.ue
    tag=os.environ['V10_TAG']
    groups=os.environ['F5_GROUPS'].split(',')
    source=PUBLIC if tag=='baseline' else work(tag)
    park,cycle,turn=OLD if tag=='baseline' else NEW
    model=source/park
    motion=source/(turn if 'taxi9' in groups else cycle)
    doc,_=unpack(model)
    assert not any(n['name'].startswith(('Gauge_','GroundSafety_','ServiceGauge_')) for n in doc['nodes'])
    rig.data['aircraft_only']=True
    clip=Clip(motion)
    rig.initialize(model)
    parts={a.get_actor_label():a.get_component_by_class(ue.SceneComponent) for a in rig.actors.get_all_level_actors()}
    checks=audit(rig,doc,parts)
    deformation.bind(rig,doc,parts)
    assert all(n in parts for n,k in clip.channels)
    rig.data.update(file=str(model),sha256=digest(model),case=tag,groups=groups,
                    motion=digest(motion),checks=checks)
    import bow_glass
    update=bow_glass.apply(parts)
    if 'oldlight' in groups:import light_editor as lights
    else:import projection10 as lights
    import projection10 as projection
    silver=projection.silver(parts)
    illumination=lights.install(rig,parts,doc,'taxi9' in groups)
    if 'taxi9' in groups:
        from turn_editor import pavement
        pavement(rig)
    if 'full_buffers' in groups:
        import precision
        precision.inspect(rig,doc,parts)
    ue.AutomationLibrary.finish_loading_before_screenshot()
    from ue_illumination import place
    bounce=place(rig.scene,ue.DirectionalLight,ue.DirectionalLightComponent,
               rot=ue.MathLibrary.find_look_at_rotation(rig.scene.cm((780,385,435)),ue.Vector()))
    bounce.set_light_color(ue.LinearColor(.91,.95,1.,1.))
    bounce.set_cast_shadows(False)
    bounce.set_specular_scale(.09)
    # Supplement the daylight canopy orbits and the sky-lit hood shots. Leave the registered
    # comparison rig untouched and make no change during either shot.
    apron_fill=None
    if 'apronlight' in groups:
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
        direction=v.get('direction',(-740,-500,210) if v['rig']=='rake' else (-460,320,840))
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
        silver(v['light'],[direction[1],direction[0],direction[2]])
        update(v['light'],[direction[1],direction[0],direction[2]])
        rig.view(key,None,v['eye_rfu_mm'],v['pitch'],v['hfov'],yaw=v['yaw'],size=size)
        rig.data['frames'][key].update(v,shadow_range_m=reach/100,key_shadow_bias=.29 if ramp else .5)
        rig.data['project']=v.get('project',True)
        rig.data['primary_off']=key.startswith('lens_')
        rig.data['frames'][key]['lamps']=illumination(v['t'])
    for group in groups:
        if group in ('apronlight','oldlight'):continue
        if group in ('rotors','powerreview','airframe','flight','frontreview','aftreview','review','turnreview','actions','systems','ground','film9','clock9','slow9','surface9','travel9'):
            sys.path.insert(0,str(HERE))
            from replay10 import play
            yield from play(rig,group,parts,clip,set_camera,apply_pose,illumination)
            continue
        if group=='readback':
            yield from playback_audit(rig,parts,clip)
            continue
        if group=='full_buffers':
            check_render_mesh(rig,{n:parts[n] for n in checks['slots']},True)
            continue
        targets=views(group)
        assert targets,group
        for key,v in targets.items():
            state=clip.pose(v['t'])
            apply_pose(ue,parts,state)
            set_camera(key,v)
            eye=rig.scene.position(parts['DesignEye_0'].get_world_location())
            rig.data['frames'][key]['eye_cm']=eye
            if not v['t']:
                assert math.dist(eye,[169.05,0,217.8])<.001,eye
            yield from rig.snap(key)
    (rig.out/'run.json').write_text(json.dumps(rig.data,indent=2))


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


if 'OCS_INSPECT' in os.environ:
    import inspection_editor as rig
    rig.iterator=review(rig)
